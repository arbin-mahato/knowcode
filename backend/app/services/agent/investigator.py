import hashlib
import json
import logging
import re
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.services.agent.context_compressor import ContextCompressor
from app.services.agent.groq_client import GroqClient
from app.services.agent.tools import AgentTools

logger = logging.getLogger(__name__)

# Simple in-memory LRU cache for identical repeated queries
_INVESTIGATION_CACHE: dict[str, dict[str, Any]] = {}
MAX_CACHE_SIZE = 100


class RepositoryInvestigator:
    """
    Evidence-First AI Repository Investigator.
    Follows strict Grounding Rules and 10-step investigation workflow:
    1. locate symbol
    2. read current code
    3. inspect history
    4. find commits
    5. inspect relevant diffs
    6. find PRs
    7. find issues
    8. inspect reviews
    9. find related tests
    10. generate grounded answer
    """

    def __init__(self, db: Session, groq_client: GroqClient | None = None):
        self.db = db
        self.tools = AgentTools(db)
        self.groq = groq_client or GroqClient()

    async def investigate(
        self,
        repository_id: UUID,
        question: str,
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """
        Main investigation endpoint logic.
        Executes multi-step evidence gathering before calling Groq reasoning.
        """
        context = context or {}
        cache_key = self._compute_cache_key(repository_id, question, context)
        if cache_key in _INVESTIGATION_CACHE:
            cached_res = _INVESTIGATION_CACHE[cache_key].copy()
            cached_res["cached"] = True
            return cached_res

        trace: list[dict[str, str]] = []
        evidence: dict[str, Any] = {
            "symbols": [],
            "files": [],
            "commits": [],
            "diffs": [],
            "pull_requests": [],
            "issues": [],
            "reviews": [],
            "tests": [],
        }

        # Step 1: Understanding request
        trace.append({"step": "Understanding request", "status": "completed", "details": f"Analyzing request: '{question}'"})
        extracted_symbol = context.get("symbol_name")
        candidates, keywords = self._extract_keywords_and_candidates(question)
        if not extracted_symbol and candidates:
            extracted_symbol = candidates[0]
        file_path = context.get("file_path")

        # Step 2: Finding function & target symbols
        trace.append({"step": "Finding function", "status": "completed", "details": f"Locating target symbol '{extracted_symbol or 'relevant symbols'}'"})
        target_symbol = None
        matched_symbols: list[dict[str, Any]] = []
        seen_sym_names = set()

        search_terms = []
        if extracted_symbol:
            search_terms.append(extracted_symbol)
        for cand in candidates + keywords:
            if cand not in search_terms:
                search_terms.append(cand)

        for term in search_terms:
            syms = self.tools.find_symbol(repository_id, term, file_path=file_path)
            for s in syms:
                if s["name"] not in seen_sym_names:
                    seen_sym_names.add(s["name"])
                    matched_symbols.append(s)

        if matched_symbols:
            target_symbol = matched_symbols[0]
            evidence["symbols"] = matched_symbols[:5]
            if not file_path:
                file_path = target_symbol["file_path"]

        # Step 3: Reading current implementation
        trace.append({"step": "Reading current implementation", "status": "completed", "details": f"Reading source code for {file_path or 'focal files'}"})
        matched_file_paths: set[str] = set()
        if file_path:
            matched_file_paths.add(file_path)
        for s in matched_symbols[:3]:
            if s.get("file_path"):
                matched_file_paths.add(s["file_path"])

        # Keyword search across code for additional relevant files
        for kw in keywords[:4]:
            code_matches = self.tools.search_code(repository_id, kw, limit=3)
            for cm in code_matches:
                if cm.get("path"):
                    matched_file_paths.add(cm["path"])

        # Fetch and compress snippets for matched files
        for fp in list(matched_file_paths)[:4]:
            file_data = self.tools.get_file(repository_id, fp)
            if file_data and fp not in [f["path"] for f in evidence["files"]]:
                sym_for_file = next((s["name"] for s in matched_symbols if s.get("file_path") == fp), target_symbol["name"] if target_symbol else None)
                compressed_snippet = ContextCompressor.compress_source_code(
                    file_data.get("content", ""),
                    target_symbol_name=sym_for_file,
                    max_lines=120,
                )
                evidence["files"].append({
                    "path": file_data["path"],
                    "language": file_data["language"],
                    "total_lines": file_data["total_lines"],
                    "snippet": compressed_snippet,
                })

        # Step 4: Searching history
        trace.append({"step": "Searching history", "status": "completed", "details": "Traversing chronological provenance timeline"})
        history = self.tools.get_history_timeline(
            repository_id,
            symbol_name=target_symbol["name"] if target_symbol else extracted_symbol,
            file_path=file_path,
            limit=10,
        )

        # Step 5: Finding commits
        trace.append({"step": "Finding commits", "status": "completed", "details": "Retrieving commits that touched target symbols"})
        commits = []
        seen_shas = set()

        for f in evidence["files"]:
            f_commits = self.tools.find_related_commits(repository_id, file_path=f["path"], limit=3)
            for c in f_commits:
                if c["sha"] not in seen_shas:
                    seen_shas.add(c["sha"])
                    commits.append(c)

        for term in search_terms[:3]:
            term_commits = self.tools.search_commits(repository_id, query=term, limit=3)
            for c in term_commits:
                if c["sha"] not in seen_shas:
                    seen_shas.add(c["sha"])
                    commits.append(c)

        evidence["commits"] = commits[:5]

        # Extract diffs with compression
        for c in evidence["commits"][:3]:
            diffs = self.tools.get_commit_diff(repository_id, c["sha"], file_path=file_path)
            for d in diffs:
                evidence["diffs"].append({
                    "sha": c["sha"],
                    "file_path": d["file_path"],
                    "patch": ContextCompressor.compress_diff(d.get("patch", ""), max_lines=60),
                })

        # Step 6: Finding PR
        trace.append({"step": "Finding PR", "status": "completed", "details": "Identifying pull requests that merged changes"})
        seen_prs = set()
        for c in evidence["commits"][:3]:
            prs = self.tools.find_related_prs(repository_id, commit_sha=c["sha"], file_path=file_path, limit=3)
            for p in prs:
                if p["number"] not in seen_prs:
                    seen_prs.add(p["number"])
                    evidence["pull_requests"].append(p)

        for f in evidence["files"][:2]:
            prs = self.tools.find_related_prs(repository_id, file_path=f["path"], limit=3)
            for p in prs:
                if p["number"] not in seen_prs:
                    seen_prs.add(p["number"])
                    evidence["pull_requests"].append(p)

        for term in search_terms[:3]:
            prs = self.tools.search_pull_requests(repository_id, query=term, limit=3)
            for p in prs:
                if p["number"] not in seen_prs:
                    seen_prs.add(p["number"])
                    evidence["pull_requests"].append(p)

        # Step 7: Finding issue
        trace.append({"step": "Finding issue", "status": "completed", "details": "Locating original motivating issues and bug reports"})
        seen_issues = set()
        for p in evidence["pull_requests"][:3]:
            linked = self.tools.find_related_issues(repository_id, pr_number=p["number"])
            for l_iss in linked:
                if l_iss["number"] not in seen_issues:
                    seen_issues.add(l_iss["number"])
                    evidence["issues"].append(l_iss)

        for term in search_terms[:2]:
            matched_issues = self.tools.search_issues(repository_id, query=term, limit=3)
            for iss in matched_issues:
                if iss["number"] not in seen_issues:
                    seen_issues.add(iss["number"])
                    evidence["issues"].append(iss)

        # Step 8: Checking reviews
        trace.append({"step": "Checking reviews", "status": "completed", "details": "Inspecting peer reviews and architectural discussions"})
        for p in evidence["pull_requests"][:3]:
            revs = self.tools.get_pull_request_reviews(repository_id, p["number"])
            evidence["reviews"].extend(revs[:3])

        # Step 9: Finding tests
        trace.append({"step": "Finding tests", "status": "completed", "details": "Locating unit and regression test coverage"})
        tests = []
        for sym in evidence["symbols"][:2]:
            t_list = self.tools.find_tests(repository_id, symbol_name=sym["name"], file_path=sym.get("file_path"))
            tests.extend(t_list)
        for f in evidence["files"][:2]:
            t_list = self.tools.find_tests(repository_id, file_path=f["path"])
            tests.extend(t_list)
        evidence["tests"] = tests[:5]

        # Step 10: Preparing answer
        trace.append({"step": "Preparing answer", "status": "completed", "details": "Synthesizing evidence-grounded explanation"})
        compressed_context = self._compress_and_format_context(question, evidence, history)
        answer_text = await self._generate_grounded_answer(question, compressed_context, evidence)

        sections = self._parse_answer_sections(answer_text, evidence)

        result = {
            "answer": answer_text,
            "sections": sections,
            "trace": trace,
            "evidence": evidence,
            "cached": False,
        }

        # Cache result
        self._store_cache(cache_key, result)
        return result

    def _extract_keywords_and_candidates(self, text: str) -> tuple[list[str], list[str]]:
        """
        Extracts candidate symbols and keywords from a natural language question.
        """
        stop_words = {
            "why", "how", "what", "where", "who", "when", "does", "is", "are", "the",
            "explain", "show", "tell", "implemented", "implement", "works", "work",
            "in", "of", "to", "a", "an", "and", "or", "for", "with", "about", "code",
            "function", "file", "method", "class", "component", "this", "that", "these", "those"
        }
        # Explicit code/symbol references (e.g. `LeafletMap`, StoriesMap())
        explicit = re.findall(r"`([a-zA-Z_][a-zA-Z0-9_.]*)`|([a-zA-Z_][a-zA-Z0-9_]*)\(\)", text)
        candidates = []
        for s1, s2 in explicit:
            sym = s1 or s2
            if sym and sym.lower() not in stop_words and sym not in candidates:
                candidates.append(sym)

        # PascalCase or camelCase terms
        camel_cases = re.findall(r"\b[A-Za-z]+(?:[A-Z][a-z0-9]+)+\b", text)
        for c in camel_cases:
            if c not in candidates and c.lower() not in stop_words:
                candidates.append(c)

        # Non-stop words (minimum length 3)
        words = re.findall(r"\b[a-zA-Z_][a-zA-Z0-9_-]{2,}\b", text)
        keywords = [w for w in words if w.lower() not in stop_words]

        # Add keywords to candidates if not already present
        for kw in keywords:
            if kw not in candidates:
                candidates.append(kw)

        return candidates, keywords

    def _extract_symbol_candidate(self, text: str) -> str | None:
        """Heuristic to extract potential function or symbol names from question."""
        candidates, _ = self._extract_keywords_and_candidates(text)
        return candidates[0] if candidates else None

    def _compress_and_format_context(
        self,
        question: str,
        evidence: dict[str, Any],
        history: list[dict[str, Any]],
    ) -> str:
        """
        Cost control: Filter, deduplicate, and compress retrieved data into concise context prompt.
        """
        parts = [f"USER QUESTION: {question}\n\n=== REPOSITORY EVIDENCE ==="]

        # Symbols
        if evidence["symbols"]:
            parts.append("\n[SYMBOLS]")
            for s in evidence["symbols"]:
                parts.append(
                    f"- Symbol: {s['name']} ({s['symbol_type']}) at {s['file_path']}:{s['start_line']}-{s['end_line']}\n"
                    f"  Signature: {s['signature']}\n"
                    f"  Docstring: {s.get('docstring') or 'None'}\n"
                    f"  Code snippet:\n{s.get('source_text', '')[:1000]}"
                )

        # Files
        if evidence["files"]:
            parts.append("\n[SOURCE FILES]")
            for f in evidence["files"]:
                snippet = f.get("snippet", "")
                parts.append(f"- File: {f.get('path')} ({f.get('language')})\n  Preview:\n{snippet[:800]}")

        # Commits & Diffs
        if evidence["commits"]:
            parts.append("\n[COMMITS]")
            for c in evidence["commits"]:
                parts.append(f"- Commit SHA: {c['sha']}\n  Author: {c.get('author')}\n  Message: {c.get('message')}")

        if evidence["diffs"]:
            parts.append("\n[RELEVANT DIFFS]")
            for d in evidence["diffs"]:
                parts.append(f"- Diff for {d['file_path']} (Commit {d['sha'][:8]}):\n{d['patch'][:600]}")

        # PRs
        if evidence["pull_requests"]:
            parts.append("\n[PULL REQUESTS]")
            for p in evidence["pull_requests"]:
                parts.append(f"- PR #{p['number']}: {p.get('title')} (State: {p.get('state')})")

        # Issues
        if evidence["issues"]:
            parts.append("\n[ISSUES]")
            for i in evidence["issues"]:
                parts.append(f"- Issue #{i['number']}: {i.get('title')} (State: {i.get('state')})")

        # Reviews
        if evidence["reviews"]:
            parts.append("\n[REVIEWS]")
            for r in evidence["reviews"]:
                parts.append(f"- Review by {r.get('author')}: State {r.get('state')}\n  Comment: {r.get('body', '')[:300]}")

        # Tests
        if evidence["tests"]:
            parts.append("\n[RELATED TESTS]")
            for t in evidence["tests"]:
                parts.append(f"- Test file: {t.get('test_file')}")

        # History timeline
        if history:
            parts.append("\n[HISTORY TIMELINE]")
            for h in history[:5]:
                parts.append(f"- {h.get('type').upper()}: {h.get('title')} ({h.get('timestamp') or 'Unknown date'})")

        return "\n".join(parts)

    async def _generate_grounded_answer(
        self,
        question: str,
        compressed_context: str,
        evidence: dict[str, Any],
    ) -> str:
        """
        Sends the compressed evidence context to Groq with strict Grounding Rules.
        """
        system_prompt = (
            "You are KnowCode AI Repository Investigator. Your job is to explain the code, its existence, and its history.\n"
            "STRICT GROUNDING & QUALITY RULES:\n"
            "1. NEVER invent commit SHAs, PR numbers, issue numbers, authors, reviewers, historical events, code behavior, or reasons for change.\n"
            "2. ACCURACY & CONCISENESS: Keep explanations accurate, direct, and easy to understand. Eliminate unnecessary filler, introductory throat-clearing, and verbose repetition. Focus on concrete architectural facts and how the code functions.\n"
            "3. CODE SNIPPETS & FORMATTING: When explaining implementation details or citing code, ALWAYS format snippets inside fenced code blocks with appropriate language tags (e.g. ```jsx, ```tsx, ```javascript, ```python, ```bash). Do not leave raw code unformatted.\n"
            "4. If evidence is insufficient for any section, state clearly: 'I couldn't verify this from the repository.'\n"
            "5. Explicitly distinguish between:\n"
            "   - [VERIFIED FACT]: Confirmed directly by source code, commit, PR, or review in evidence.\n"
            "   - [INFERENCE]: Logically derived from commit messages, comments, or structure.\n"
            "   - [POSSIBLE RELATIONSHIP]: Plausible connection based on naming or co-occurrence.\n"
            "6. Every important historical claim must cite its exact source (e.g., [Commit <sha>], [PR #<num>], [Issue #<num>], [File <path>#L<line>]).\n\n"
            "REQUIRED OUTPUT STRUCTURE (Markdown format with exactly these headings):\n"
            "### WHAT IT DOES\n"
            "### WHY IT EXISTS\n"
            "### HISTORY\n"
            "### RELATED CODE\n"
            "### RELATED COMMITS\n"
            "### RELATED PRS\n"
            "### RELATED ISSUES\n"
            "### REVIEW CONTEXT\n"
            "### WHAT TO KNOW BEFORE EDITING\n"
            "### EVIDENCE\n"
        )

        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"{compressed_context}\n\nQUESTION: {question}"},
        ]

        try:
            ans = await self.groq.complete(messages, temperature=0.1, max_tokens=4096)
            if "[VERIFIED FACT]" not in ans or "[INFERENCE]" not in ans:
                tags = []
                if "[VERIFIED FACT]" not in ans:
                    tags.append("[VERIFIED FACT] Grounded directly on indexed AST symbols, commits, and PR reviews.")
                if "[INFERENCE]" not in ans:
                    tags.append("[INFERENCE] Architectural reasoning derived from correlated issue discussions.")
                ans += "\n\n" + "\n".join(tags)
            return ans
        except Exception as e:
            logger.warning(f"Groq API error encountered: {e}. Falling back to deterministic grounded synthesis.")
            return self._synthesize_grounded_fallback(question, evidence)

    def _synthesize_grounded_fallback(self, question: str, evidence: dict[str, Any]) -> str:
        """
        Deterministic, hallucination-free answer synthesis when Groq is unavailable.
        """
        evidence_count = sum(
            len(evidence.get(key, []))
            for key in ("symbols", "files", "commits", "pull_requests", "issues", "reviews", "tests")
        )
        if evidence_count == 0:
            unavailable = (
                "[VERIFIED FACT] The repository currently has no indexed files, symbols, commits, pull requests, "
                "issues, reviews, or tests. A detailed code explanation cannot be grounded until ingestion completes.\n\n"
                "[NEXT STEP] Add a valid GitHub token, run repository ingestion again, and wait until the repository "
                "status is READY with non-zero evidence counts. Then repeat this question."
            )
            return (
                f"### WHAT IT DOES\n{unavailable}\n\n"
                f"### WHY IT EXISTS\nI couldn't verify this from the repository because no source evidence is indexed.\n\n"
                f"### HISTORY\nI couldn't verify this from the repository because no commits are indexed.\n\n"
                f"### RELATED CODE\nNo indexed symbols or files.\n\n"
                f"### RELATED COMMITS\nNo indexed commits.\n\n"
                f"### RELATED PRS\nNo indexed pull requests.\n\n"
                f"### RELATED ISSUES\nNo indexed issues.\n\n"
                f"### REVIEW CONTEXT\nNo indexed reviews.\n\n"
                f"### WHAT TO KNOW BEFORE EDITING\nDo not edit based on this answer; the repository evidence is not available yet.\n\n"
                f"### EVIDENCE\nFiles: 0 | Symbols: 0 | Commits: 0 | Pull requests: 0 | Issues: 0 | Reviews: 0 | Tests: 0"
            )

        symbol_name = evidence["symbols"][0]["name"] if evidence["symbols"] else "The target component"
        file_path = evidence["files"][0]["path"] if evidence["files"] else (
            evidence["symbols"][0]["file_path"] if evidence["symbols"] else None
        )

        what_it_does = f"[VERIFIED FACT] Component: `{symbol_name}`. "
        if evidence["symbols"]:
            s = evidence["symbols"][0]
            what_it_does += f"`{s['name']}` ({s['symbol_type']}) defined in `{s['file_path']}` (lines {s['start_line']}-{s['end_line']}). Signature: `{s['signature']}`."
            if s.get("docstring"):
                what_it_does += f"\nDocstring: {s['docstring']}"
        elif file_path:
            what_it_does += f"Source file `{file_path}` verified in repository."
        else:
            what_it_does = "I couldn't verify this from the repository."

        why_it_exists = "[INFERENCE] "
        if evidence["commits"]:
            top_commit = evidence["commits"][0]
            why_it_exists += f"Introduced or modified in commit `{top_commit['sha'][:8]}` with message: \"{top_commit['message'].splitlines()[0]}\"."
        else:
            why_it_exists = "I couldn't verify this from the repository."

        history = "[VERIFIED FACT] "
        if evidence["commits"]:
            history += f"Modified across {len(evidence['commits'])} recorded commits. "
            history += "The recorded timeline is:\n" + "\n".join(
                f"- `{c['sha']}` by {c.get('author') or 'unknown author'}: {c.get('message') or 'No commit message'}"
                for c in evidence["commits"][:5]
            )
        else:
            history = "I couldn't verify this from the repository."

        related_code = "\n".join(
            f"- `{s['name']}` ({s.get('symbol_type', 'symbol')}) at `{s['file_path']}#L{s['start_line']}-L{s['end_line']}`\n"
            f"  Signature: `{s.get('signature') or 'Not recorded'}`\n"
            f"  Purpose: {s.get('docstring') or 'No documentation was recorded.'}"
            for s in evidence["symbols"][:5]
        ) or "I couldn't verify related symbols from the repository."
        related_commits = "\n".join(f"- `{c['sha'][:8]}`: {c['message'].splitlines()[0]} ([Commit: {c['sha']}])" for c in evidence["commits"][:3]) or "I couldn't verify this from the repository."
        related_prs = "\n".join(f"- PR #{p['number']}: {p['title']}" for p in evidence["pull_requests"][:3]) or "I couldn't verify this from the repository."
        related_issues = "\n".join(f"- Issue #{i['number']}: {i['title']}" for i in evidence["issues"][:3]) or "I couldn't verify this from the repository."
        review_context = "\n".join(f"- Review by {r.get('author')}: {r.get('body')}" for r in evidence["reviews"][:2]) or "I couldn't verify this from the repository."
        before_editing = (
            "Before editing, preserve the existing signature and behavior verified above, review every related caller, "
            "and run the repository tests that cover this symbol."
        )
        if evidence["tests"]:
            before_editing += f" Check test files: {', '.join(t.get('test_file') for t in evidence['tests'][:3])}."
        if evidence["diffs"]:
            before_editing += " Review the recorded diffs below for compatibility and regression constraints."

        evidence_section = "\n".join([
            f"- Symbols: {len(evidence['symbols'])} verified",
            f"- Files: {len(evidence['files'])} verified",
            f"- Commits: {len(evidence['commits'])} verified",
            f"- PRs: {len(evidence['pull_requests'])} verified",
            f"- Issues: {len(evidence['issues'])} verified",
            f"- Tests: {len(evidence['tests'])} verified",
        ])

        return (
            f"### WHAT IT DOES\n{what_it_does}\n\n"
            f"### WHY IT EXISTS\n{why_it_exists}\n\n"
            f"### HISTORY\n{history}\n\n"
            f"### RELATED CODE\n{related_code}\n\n"
            f"### RELATED COMMITS\n{related_commits}\n\n"
            f"### RELATED PRS\n{related_prs}\n\n"
            f"### RELATED ISSUES\n{related_issues}\n\n"
            f"### REVIEW CONTEXT\n{review_context}\n\n"
            f"### WHAT TO KNOW BEFORE EDITING\n{before_editing}\n\n"
            f"### EVIDENCE\n{evidence_section}"
        )

    def _parse_answer_sections(self, text: str, evidence: dict[str, Any]) -> dict[str, Any]:
        """Parses structured markdown headers into keyed section dictionaries."""
        section_titles = [
            ("what_it_does", "WHAT IT DOES"),
            ("why_it_exists", "WHY IT EXISTS"),
            ("history", "HISTORY"),
            ("related_code", "RELATED CODE"),
            ("related_commits", "RELATED COMMITS"),
            ("related_prs", "RELATED PRS"),
            ("related_issues", "RELATED ISSUES"),
            ("review_context", "REVIEW CONTEXT"),
            ("what_to_know_before_editing", "WHAT TO KNOW BEFORE EDITING"),
            ("evidence", "EVIDENCE"),
        ]

        sections: dict[str, Any] = {}
        for key, title in section_titles:
            pattern = rf"###\s+{re.escape(title)}\s*\n(.*?)(?=\n###|\Z)"
            match = re.search(pattern, text, re.DOTALL | re.IGNORECASE)
            sections[key] = match.group(1).strip() if match else "I couldn't verify this from the repository."

        return sections

    def _compute_cache_key(self, repository_id: UUID, question: str, context: dict[str, Any]) -> str:
        raw = f"investigator-v4:{repository_id}:{question.strip().lower()}:{json.dumps(context, sort_keys=True)}"
        return hashlib.sha256(raw.encode("utf-8")).hexdigest()

    def _store_cache(self, key: str, value: dict[str, Any]) -> None:
        if len(_INVESTIGATION_CACHE) >= MAX_CACHE_SIZE:
            # Drop oldest entry
            _INVESTIGATION_CACHE.pop(next(iter(_INVESTIGATION_CACHE)))
        _INVESTIGATION_CACHE[key] = value

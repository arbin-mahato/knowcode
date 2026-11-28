import logging
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    CommitFile,
    File,
    Issue,
    PullRequest,
    Relationship,
    RelationshipType,
    Symbol,
)
from app.services.knowledge.diff_analyzer import patch_touches_line_range
from app.services.knowledge.issue_linker import (
    extract_closing_issue_references,
    extract_issue_references,
)

logger = logging.getLogger(__name__)


class KnowledgeLinker:
    """
    Builds verified code and history relationships across entities:
    - PR -> Issue (FIXES or REFERENCES)
    - Commit -> PR (TOUCHES / INTRODUCED_BY)
    - Symbol -> Commit (INTRODUCED_BY, MODIFIED_BY)
    - File -> Test (TESTED_BY)
    """

    def __init__(self, db: Session):
        self.db = db

    def link_repository(self, repository_id: UUID) -> int:
        """Execute full relationship linking for repository."""
        created_count = 0
        created_count += self._link_files_to_symbols(repository_id)
        created_count += self._link_prs_to_issues(repository_id)
        created_count += self._link_commits_to_prs(repository_id)
        created_count += self._link_symbols_to_commits(repository_id)
        created_count += self._link_tests_to_code(repository_id)
        created_count += self._link_symbol_calls(repository_id)
        self.db.commit()
        return created_count

    def _link_files_to_symbols(self, repo_id: UUID) -> int:
        """Create deterministic structural edges for every parsed symbol."""
        count = 0
        rows = (
            self.db.query(File, Symbol)
            .join(Symbol, Symbol.file_id == File.id)
            .filter(File.repository_id == repo_id)
            .all()
        )
        for file_obj, symbol in rows:
            count += self._create_rel(
                repo_id=repo_id,
                source_type="file",
                source_id=str(file_obj.id),
                target_type="symbol",
                target_id=str(symbol.id),
                rel_type=RelationshipType.DEFINES,
                is_inferred=False,
                confidence=1.0,
            )
        return count

    def _create_rel(
        self,
        repo_id: UUID,
        source_type: str,
        source_id: str,
        target_type: str,
        target_id: str,
        rel_type: RelationshipType,
        is_inferred: bool = False,
        confidence: float = 1.0,
        metadata: dict | None = None,
    ):
        existing = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repo_id,
                source_type=source_type,
                source_id=str(source_id),
                target_type=target_type,
                target_id=str(target_id),
                relationship_type=rel_type,
            )
            .first()
        )
        if not existing:
            rel = Relationship(
                repository_id=repo_id,
                source_type=source_type,
                source_id=str(source_id),
                target_type=target_type,
                target_id=str(target_id),
                relationship_type=rel_type,
                is_inferred=is_inferred,
                confidence=confidence,
                metadata_json=metadata or {},
            )
            self.db.add(rel)
            return 1
        return 0

    def _link_prs_to_issues(self, repo_id: UUID) -> int:
        count = 0
        prs = self.db.query(PullRequest).filter_by(repository_id=repo_id).all()
        issue_map = {
            i.number: i
            for i in self.db.query(Issue).filter_by(repository_id=repo_id).all()
        }

        for pr in prs:
            # 1. Closing references
            closing_nums = extract_closing_issue_references(pr.body)
            for num in closing_nums:
                if num in issue_map:
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="pull_request",
                        source_id=str(pr.id),
                        target_type="issue",
                        target_id=str(issue_map[num].id),
                        rel_type=RelationshipType.FIXES,
                        is_inferred=False,
                        confidence=1.0,
                    )

            # 2. General references
            all_refs = extract_issue_references(pr.body)
            for num in all_refs:
                if num in issue_map and num not in closing_nums:
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="pull_request",
                        source_id=str(pr.id),
                        target_type="issue",
                        target_id=str(issue_map[num].id),
                        rel_type=RelationshipType.REFERENCES,
                        is_inferred=False,
                        confidence=0.9,
                    )
        return count

    def _link_commits_to_prs(self, repo_id: UUID) -> int:
        count = 0
        commits = self.db.query(Commit).filter_by(repository_id=repo_id).all()
        pr_map = {
            p.number: p
            for p in self.db.query(PullRequest).filter_by(repository_id=repo_id).all()
        }

        for c in commits:
            # 1. Direct foreign key link if commit belongs to a PR
            if c.pull_request_id:
                count += self._create_rel(
                    repo_id=repo_id,
                    source_type="commit",
                    source_id=c.sha,
                    target_type="pull_request",
                    target_id=str(c.pull_request_id),
                    rel_type=RelationshipType.TOUCHES,
                    is_inferred=False,
                    confidence=1.0,
                )

            # 2. PR reference in commit message e.g. "Merge pull request #123"
            pr_refs = extract_issue_references(c.message)
            for num in pr_refs:
                if num in pr_map:
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="commit",
                        source_id=c.sha,
                        target_type="pull_request",
                        target_id=str(pr_map[num].id),
                        rel_type=RelationshipType.TOUCHES,
                        is_inferred=False,
                        confidence=1.0,
                    )
                    if not c.pull_request_id:
                        c.pull_request_id = pr_map[num].id
        return count

    def _link_symbols_to_commits(self, repo_id: UUID) -> int:
        count = 0
        symbols = (
            self.db.query(Symbol)
            .join(File, Symbol.file_id == File.id)
            .filter(File.repository_id == repo_id)
            .all()
        )

        for sym in symbols:
            file_obj = self.db.query(File).filter_by(id=sym.file_id).first()
            if not file_obj:
                continue

            # Find commit files touching this file
            c_files = (
                self.db.query(CommitFile)
                .join(Commit, CommitFile.commit_sha == Commit.sha)
                .filter(
                    Commit.repository_id == repo_id,
                    (CommitFile.file_id == file_obj.id) | (CommitFile.filename == file_obj.path),
                )
                .order_by(Commit.committed_at.asc())
                .all()
            )

            is_first = True
            for cf in c_files:
                if patch_touches_line_range(cf.patch, sym.start_line, sym.end_line):
                    rel_type = (
                        RelationshipType.INTRODUCED_BY
                        if is_first
                        else RelationshipType.MODIFIED_BY
                    )
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="symbol",
                        source_id=str(sym.id),
                        target_type="commit",
                        target_id=cf.commit_sha,
                        rel_type=rel_type,
                        is_inferred=(cf.patch is None),
                        confidence=1.0 if cf.patch else 0.8,
                    )
                    is_first = False
        return count

    def _link_tests_to_code(self, repo_id: UUID) -> int:
        count = 0
        files = self.db.query(File).filter_by(repository_id=repo_id).all()
        test_files = [f for f in files if "test" in f.path.lower()]
        code_files = [f for f in files if "test" not in f.path.lower()]

        for tf in test_files:
            # Match tests like test_sort.py -> sort.py or sort.test.ts -> sort.ts
            base_name = tf.path.split("/")[-1].lower()
            clean_name = base_name.replace("test_", "").replace("_test", "").replace(".test", "")

            for cf in code_files:
                target_base = cf.path.split("/")[-1].lower()
                if clean_name in target_base:
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="file",
                        source_id=str(cf.id),
                        target_type="file",
                        target_id=str(tf.id),
                        rel_type=RelationshipType.TESTED_BY,
                        is_inferred=True,
                        confidence=0.85,
                    )
        return count

    def _link_symbol_calls(self, repo_id: UUID) -> int:
        """Extract function/method call edges between symbols in the repository."""
        count = 0
        symbols = (
            self.db.query(Symbol, File)
            .join(File, Symbol.file_id == File.id)
            .filter(File.repository_id == repo_id)
            .all()
        )
        if not symbols:
            return 0

        # Map symbol base name -> list of (Symbol, File)
        symbol_map: dict[str, list[tuple[Symbol, File]]] = {}
        for sym, f in symbols:
            base_name = sym.name.split(".")[-1]
            symbol_map.setdefault(base_name, []).append((sym, f))

        from app.services.parser.javascript import JavaScriptParser
        from app.services.parser.python import PythonParser

        js_parser = JavaScriptParser(is_typescript=True)
        py_parser = PythonParser()

        for caller_sym, caller_file in symbols:
            if not caller_sym.code_content:
                continue
            calls: list[str] = []
            try:
                code_bytes = caller_sym.code_content.encode("utf-8")
                if caller_file.language in ("TypeScript", "JavaScript"):
                    tree = js_parser.parser.parse(code_bytes)
                    calls = js_parser._extract_calls(tree.root_node)
                elif caller_file.language == "Python":
                    tree = py_parser.parser.parse(code_bytes)
                    calls = py_parser._extract_calls(tree.root_node)
            except Exception:
                pass

            caller_base = caller_sym.name.split(".")[-1]
            for callee_name in set(calls):
                if callee_name == caller_base:
                    continue
                targets = symbol_map.get(callee_name)
                if targets:
                    same_file_target = next(
                        (t for t in targets if t[1].id == caller_file.id), None
                    )
                    chosen_sym, chosen_file = same_file_target or targets[0]
                    count += self._create_rel(
                        repo_id=repo_id,
                        source_type="symbol",
                        source_id=str(caller_sym.id),
                        target_type="symbol",
                        target_id=str(chosen_sym.id),
                        rel_type=RelationshipType.CALLS,
                        is_inferred=False,
                        confidence=1.0,
                        metadata={
                            "caller_name": caller_sym.name,
                            "callee_name": chosen_sym.name,
                            "caller_file": caller_file.path,
                            "callee_file": chosen_file.path,
                        },
                    )
        return count

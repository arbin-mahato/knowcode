import logging
from typing import Any
from uuid import UUID

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    CommitFile,
    File,
    Issue,
    IssueComment,
    PullRequest,
    PullRequestFile,
    PullRequestReview,
    Relationship,
    RelationshipType,
    Symbol,
)
from app.services.retrieval.retriever import HybridRetriever

logger = logging.getLogger(__name__)


class AgentTools:
    """
    Deterministic repository investigation tools for the KnowCode Agent.
    All answers are grounded in database evidence.
    """

    def __init__(self, db: Session):
        self.db = db
        self.retriever = HybridRetriever(db)

    # 1. search_code
    def search_code(
        self,
        repository_id: UUID,
        query: str,
        path_pattern: str | None = None,
        language: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search code symbols and file paths matching query text or pattern."""
        q = f"%{query}%"
        db_query = (
            self.db.query(Symbol, File)
            .join(File, Symbol.file_id == File.id)
            .filter(
                File.repository_id == repository_id,
                or_(
                    Symbol.code_content.ilike(q),
                    Symbol.name.ilike(q),
                    File.path.ilike(q),
                ),
            )
        )
        if path_pattern:
            db_query = db_query.filter(File.path.ilike(f"%{path_pattern}%"))
        if language:
            db_query = db_query.filter(File.language.ilike(language))

        results = []
        rows = db_query.limit(limit).all()
        for s, f in rows:
            lines = (s.code_content or "").splitlines()
            matching_lines = [
                {"line_number": s.start_line + idx, "content": line.strip()}
                for idx, line in enumerate(lines)
                if query.lower() in line.lower()
            ][:5]
            results.append({
                "file_id": str(f.id),
                "path": f.path,
                "symbol_name": s.name,
                "language": f.language,
                "matches": matching_lines,
            })
        return results

    # 2. get_file
    def get_file(
        self,
        repository_id: UUID,
        path: str,
        start_line: int | None = None,
        end_line: int | None = None,
    ) -> dict[str, Any] | None:
        """Get file contents and symbols, optionally sliced with line bounds."""
        file_obj = (
            self.db.query(File)
            .filter_by(repository_id=repository_id, path=path)
            .first()
        )
        if not file_obj:
            return None

        # Reconstruct or gather code content from symbols in this file
        symbols = (
            self.db.query(Symbol)
            .filter_by(file_id=file_obj.id)
            .order_by(Symbol.start_line)
            .all()
        )
        file_code = "\n".join(s.code_content or "" for s in symbols if s.code_content)
        lines = file_code.splitlines()
        total_lines = len(lines) if lines else 1
        s = max(1, start_line) if start_line is not None else 1
        e = min(total_lines, end_line) if end_line is not None else total_lines

        sliced_content = "\n".join(lines[s - 1: e]) if lines else file_code
        return {
            "file_id": str(file_obj.id),
            "path": file_obj.path,
            "language": file_obj.language,
            "total_lines": total_lines,
            "start_line": s,
            "end_line": e,
            "content": sliced_content,
        }

    # 3. find_symbol
    def find_symbol(
        self,
        repository_id: UUID,
        name: str,
        symbol_type: str | None = None,
        file_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Find symbols by name, symbol type, and optional file path."""
        query = (
            self.db.query(Symbol, File)
            .join(File, Symbol.file_id == File.id)
            .filter(File.repository_id == repository_id, Symbol.name.ilike(f"%{name}%"))
        )
        if symbol_type:
            query = query.filter(Symbol.symbol_type.ilike(symbol_type))
        if file_path:
            query = query.filter(File.path.ilike(f"%{file_path}%"))

        rows = query.all()
        return [
            {
                "symbol_id": str(s.id),
                "name": s.name,
                "symbol_type": s.symbol_type,
                "file_path": f.path,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "signature": s.signature,
                "docstring": s.docstring,
                "source_text": s.code_content,
            }
            for s, f in rows
        ]

    # 4. get_function_context
    def get_function_context(
        self,
        repository_id: UUID,
        symbol_name: str,
        file_path: str | None = None,
    ) -> dict[str, Any] | None:
        """Retrieve full function code, enclosing file, and surrounding context."""
        matches = self.find_symbol(
            repository_id=repository_id,
            name=symbol_name,
            symbol_type="function",
            file_path=file_path,
        )
        if not matches:
            matches = self.find_symbol(
                repository_id=repository_id,
                name=symbol_name,
                symbol_type="method",
                file_path=file_path,
            )
        if not matches:
            return None

        primary = matches[0]
        relationships = (
            self.db.query(Relationship)
            .filter_by(repository_id=repository_id, source_id=primary["symbol_id"])
            .all()
        )
        
        # Real callers: symbols that call primary symbol
        caller_rels = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                target_type="symbol",
                target_id=str(primary["symbol_id"]),
                relationship_type=RelationshipType.CALLS,
            )
            .all()
        )
        callers = []
        for cr in caller_rels:
            c_sym = self.db.query(Symbol, File).join(File, Symbol.file_id == File.id).filter(Symbol.id == UUID(cr.source_id)).first()
            if c_sym:
                callers.append({
                    "symbol_name": c_sym.Symbol.name,
                    "file_path": c_sym.File.path,
                    "line": c_sym.Symbol.start_line,
                })

        # Real dependencies: symbols called by primary symbol
        callee_rels = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                source_type="symbol",
                source_id=str(primary["symbol_id"]),
                relationship_type=RelationshipType.CALLS,
            )
            .all()
        )
        callees = []
        for cl in callee_rels:
            c_sym = self.db.query(Symbol, File).join(File, Symbol.file_id == File.id).filter(Symbol.id == UUID(cl.target_id)).first()
            if c_sym:
                callees.append({
                    "symbol_name": c_sym.Symbol.name,
                    "file_path": c_sym.File.path,
                    "line": c_sym.Symbol.start_line,
                })

        return {
            "symbol": primary,
            "callers": callers,
            "dependencies": callees,
            "relationships": [
                {"type": r.relationship_type.value, "target": r.target_id, "confidence": r.confidence}
                for r in relationships
            ],
        }

    # 5. get_class_context
    def get_class_context(
        self,
        repository_id: UUID,
        class_name: str,
        file_path: str | None = None,
    ) -> dict[str, Any] | None:
        """Retrieve class definition, methods, docstrings, and context."""
        matches = self.find_symbol(
            repository_id=repository_id,
            name=class_name,
            symbol_type="class",
            file_path=file_path,
        )
        if not matches:
            return None

        cls_symbol = matches[0]
        methods = (
            self.db.query(Symbol, File)
            .join(File, Symbol.file_id == File.id)
            .filter(
                File.repository_id == repository_id,
                File.path == cls_symbol["file_path"],
                Symbol.start_line >= cls_symbol["start_line"],
                Symbol.end_line <= cls_symbol["end_line"],
                Symbol.symbol_type.in_(["method", "function"]),
            )
            .all()
        )
        return {
            "class": cls_symbol,
            "methods": [
                {
                    "symbol_id": str(s.id),
                    "name": s.name,
                    "signature": s.signature,
                    "start_line": s.start_line,
                    "end_line": s.end_line,
                }
                for s, _ in methods
            ],
        }

    # 6. search_commits
    def search_commits(
        self,
        repository_id: UUID,
        query: str | None = None,
        author: str | None = None,
        path: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search commits by message keyword, author, or touched file path."""
        db_query = self.db.query(Commit).filter(Commit.repository_id == repository_id)
        if query:
            db_query = db_query.filter(Commit.message.ilike(f"%{query}%"))
        if author:
            db_query = db_query.filter(Commit.author_name.ilike(f"%{author}%"))
        if path:
            db_query = db_query.join(CommitFile, Commit.sha == CommitFile.commit_sha).filter(
                CommitFile.filename.ilike(f"%{path}%")
            )

        commits = db_query.order_by(desc(Commit.committed_at)).limit(limit).all()
        return [
            {
                "sha": c.sha,
                "message": c.message,
                "author": c.author_name,
                "date": c.committed_at.isoformat() if c.committed_at else None,
            }
            for c in commits
        ]

    # 7. get_commit
    def get_commit(self, repository_id: UUID, sha: str) -> dict[str, Any] | None:
        """Get commit details including changed files and stats."""
        commit = (
            self.db.query(Commit)
            .filter_by(repository_id=repository_id, sha=sha)
            .first()
        )
        if not commit:
            return None

        commit_files = self.db.query(CommitFile).filter_by(commit_sha=commit.sha).all()
        return {
            "sha": commit.sha,
            "message": commit.message,
            "author_name": commit.author_name,
            "author_email": commit.author_email,
            "date": commit.committed_at.isoformat() if commit.committed_at else None,
            "files": [
                {
                    "path": cf.filename,
                    "status": cf.status,
                    "additions": cf.additions,
                    "deletions": cf.deletions,
                }
                for cf in commit_files
            ],
        }

    # 8. get_commit_diff
    def get_commit_diff(
        self,
        repository_id: UUID,
        sha: str,
        file_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get patches and diffs associated with a commit."""
        commit = self.db.query(Commit).filter_by(repository_id=repository_id, sha=sha).first()
        if not commit:
            return []

        q = self.db.query(CommitFile).filter_by(commit_sha=commit.sha)
        if file_path:
            q = q.filter(CommitFile.filename.ilike(f"%{file_path}%"))
        files = q.all()
        return [
            {
                "file_path": f.filename,
                "status": f.status,
                "patch": f.patch or "",
                "additions": f.additions,
                "deletions": f.deletions,
            }
            for f in files
        ]

    # 9. search_pull_requests
    def search_pull_requests(
        self,
        repository_id: UUID,
        query: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search pull requests by title/body keywords or state."""
        db_query = self.db.query(PullRequest).filter(PullRequest.repository_id == repository_id)
        if query:
            db_query = db_query.filter(
                or_(PullRequest.title.ilike(f"%{query}%"), PullRequest.body.ilike(f"%{query}%"))
            )
        if state:
            db_query = db_query.filter(PullRequest.state.ilike(state))

        prs = db_query.order_by(desc(PullRequest.created_at)).limit(limit).all()
        return [
            {
                "number": p.number,
                "title": p.title,
                "state": p.state,
                "is_merged": p.is_merged,
                "created_at": p.created_at.isoformat() if p.created_at else None,
            }
            for p in prs
        ]

    # 10. get_pull_request
    def get_pull_request(self, repository_id: UUID, number: int) -> dict[str, Any] | None:
        """Get pull request details and affected files."""
        pr = self.db.query(PullRequest).filter_by(repository_id=repository_id, number=number).first()
        if not pr:
            return None

        pr_files = self.db.query(PullRequestFile).filter_by(pull_request_id=pr.id).all()
        author_name = "contributor"
        if pr.author_contributor and pr.author_contributor.username:
            author_name = pr.author_contributor.username
        else:
            commit_author = self.db.query(Commit).filter_by(pull_request_id=pr.id).first()
            if commit_author and commit_author.author_name:
                author_name = commit_author.author_name

        return {
            "number": pr.number,
            "title": pr.title,
            "body": pr.body,
            "state": pr.state,
            "is_merged": pr.is_merged,
            "author": author_name,
            "created_at": pr.created_at.isoformat() if pr.created_at else None,
            "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
            "files": [
                {
                    "path": pf.filename,
                    "status": pf.status,
                    "additions": pf.additions,
                    "deletions": pf.deletions,
                }
                for pf in pr_files
            ],
        }

    # 11. get_pull_request_diff
    def get_pull_request_diff(
        self,
        repository_id: UUID,
        number: int,
        file_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Get diffs associated with a pull request."""
        pr = self.db.query(PullRequest).filter_by(repository_id=repository_id, number=number).first()
        if not pr:
            return []

        q = self.db.query(PullRequestFile).filter_by(pull_request_id=pr.id)
        if file_path:
            q = q.filter(PullRequestFile.filename.ilike(f"%{file_path}%"))
        files = q.all()
        return [
            {
                "file_path": f.filename,
                "status": f.status,
                "patch": f.patch or "",
                "additions": f.additions,
                "deletions": f.deletions,
            }
            for f in files
        ]

    # 12. get_pull_request_reviews
    def get_pull_request_reviews(self, repository_id: UUID, number: int) -> list[dict[str, Any]]:
        """Get reviews and reviewer comments for a pull request."""
        pr = self.db.query(PullRequest).filter_by(repository_id=repository_id, number=number).first()
        if not pr:
            return []

        reviews = self.db.query(PullRequestReview).filter_by(pull_request_id=pr.id).all()
        return [
            {
                "review_id": str(r.id),
                "author": r.reviewer_name,
                "state": r.state,
                "body": r.body,
                "submitted_at": r.submitted_at.isoformat() if r.submitted_at else None,
            }
            for r in reviews
        ]

    # 13. search_issues
    def search_issues(
        self,
        repository_id: UUID,
        query: str | None = None,
        state: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Search issues by title/body keywords or state."""
        db_query = self.db.query(Issue).filter(Issue.repository_id == repository_id)
        if query:
            db_query = db_query.filter(
                or_(Issue.title.ilike(f"%{query}%"), Issue.body.ilike(f"%{query}%"))
            )
        if state:
            db_query = db_query.filter(Issue.state.ilike(state))

        issues = db_query.order_by(desc(Issue.created_at)).limit(limit).all()
        return [
            {
                "number": i.number,
                "title": i.title,
                "state": i.state,
                "created_at": i.created_at.isoformat() if i.created_at else None,
            }
            for i in issues
        ]

    # 14. get_issue
    def get_issue(self, repository_id: UUID, number: int) -> dict[str, Any] | None:
        """Get issue details, body, state, and labels."""
        issue = self.db.query(Issue).filter_by(repository_id=repository_id, number=number).first()
        if not issue:
            return None

        return {
            "number": issue.number,
            "title": issue.title,
            "body": issue.body,
            "state": issue.state,
            "created_at": issue.created_at.isoformat() if issue.created_at else None,
            "closed_at": issue.closed_at.isoformat() if issue.closed_at else None,
        }

    # 15. get_issue_comments
    def get_issue_comments(self, repository_id: UUID, number: int) -> list[dict[str, Any]]:
        """Get discussion comments for an issue."""
        issue = self.db.query(Issue).filter_by(repository_id=repository_id, number=number).first()
        if not issue:
            return []

        comments = (
            self.db.query(IssueComment)
            .filter_by(issue_id=issue.id)
            .order_by(IssueComment.created_at)
            .all()
        )
        return [
            {
                "comment_id": str(c.id),
                "body": c.body,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in comments
        ]

    # 16. find_related_files
    def find_related_files(self, repository_id: UUID, file_path: str, limit: int = 10) -> list[dict[str, Any]]:
        """Find files related through imports, co-modification, or test naming."""
        rels = (
            self.db.query(Relationship)
            .filter(
                Relationship.repository_id == repository_id,
                or_(
                    Relationship.source_id.ilike(f"%{file_path}%"),
                    Relationship.target_id.ilike(f"%{file_path}%"),
                ),
            )
            .limit(limit)
            .all()
        )
        related = []
        for r in rels:
            other = r.target_id if file_path in r.source_id else r.source_id
            related.append({
                "path": other,
                "relationship": r.relationship_type.value,
                "confidence": r.confidence,
                "is_inferred": r.is_inferred,
            })
        return related

    # 17. find_related_symbols
    def find_related_symbols(self, repository_id: UUID, symbol_name: str, limit: int = 10) -> list[dict[str, Any]]:
        """Find symbols calling or called by a symbol."""
        symbols = self.find_symbol(repository_id, symbol_name)
        if not symbols:
            return []

        symbol_id = symbols[0]["symbol_id"]
        rels = (
            self.db.query(Relationship)
            .filter(
                Relationship.repository_id == repository_id,
                or_(
                    Relationship.source_id == symbol_id,
                    Relationship.target_id == symbol_id,
                ),
            )
            .limit(limit)
            .all()
        )
        results = []
        for r in rels:
            results.append({
                "source": r.source_id,
                "target": r.target_id,
                "type": r.relationship_type.value,
                "confidence": r.confidence,
            })
        return results

    # 18. find_related_commits
    def find_related_commits(
        self,
        repository_id: UUID,
        file_path: str | None = None,
        symbol_name: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Find commits that modified a file or introduced/modified a symbol."""
        if file_path:
            return self.search_commits(repository_id=repository_id, path=file_path, limit=limit)
        if symbol_name:
            symbols = self.find_symbol(repository_id, symbol_name)
            if symbols:
                return self.search_commits(repository_id=repository_id, path=symbols[0]["file_path"], limit=limit)
        return []

    # 19. find_related_prs
    def find_related_prs(
        self,
        repository_id: UUID,
        commit_sha: str | None = None,
        issue_number: int | None = None,
        file_path: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Find PRs related to a commit SHA, linked issue, or modified file."""
        if commit_sha:
            commit = self.db.query(Commit).filter_by(repository_id=repository_id, sha=commit_sha).first()
            if commit and commit.pull_request_id:
                pr = self.db.query(PullRequest).filter_by(id=commit.pull_request_id).first()
                if pr:
                    return [{"number": pr.number, "title": pr.title, "state": pr.state}]

        if issue_number:
            rels = (
                self.db.query(Relationship)
                .filter(
                    Relationship.repository_id == repository_id,
                    Relationship.relationship_type == RelationshipType.FIXES,
                    Relationship.target_id == str(issue_number),
                )
                .limit(limit)
                .all()
            )
            pr_numbers = [r.source_id for r in rels]
            if pr_numbers:
                prs = self.db.query(PullRequest).filter(
                    PullRequest.repository_id == repository_id,
                    PullRequest.number.in_([int(n) for n in pr_numbers if n.isdigit()]),
                ).all()
                return [{"number": p.number, "title": p.title, "state": p.state} for p in prs]

        if file_path:
            pr_files = (
                self.db.query(PullRequestFile, PullRequest)
                .join(PullRequest, PullRequestFile.pull_request_id == PullRequest.id)
                .filter(PullRequest.repository_id == repository_id, PullRequestFile.filename.ilike(f"%{file_path}%"))
                .limit(limit)
                .all()
            )
            return [{"number": p.number, "title": p.title, "state": p.state} for _, p in pr_files]

        return []

    # 20. find_related_issues
    def find_related_issues(
        self,
        repository_id: UUID,
        pr_number: int | None = None,
        commit_sha: str | None = None,
        query: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """Find issues linked to a PR, commit, or matching query."""
        if pr_number:
            rels = (
                self.db.query(Relationship)
                .filter(
                    Relationship.repository_id == repository_id,
                    Relationship.source_type == "pull_request",
                    Relationship.source_id == str(pr_number),
                )
                .all()
            )
            issue_nums = [int(r.target_id) for r in rels if r.target_id.isdigit()]
            if issue_nums:
                issues = self.db.query(Issue).filter(
                    Issue.repository_id == repository_id,
                    Issue.number.in_(issue_nums),
                ).all()
                return [{"number": i.number, "title": i.title, "state": i.state} for i in issues]

        if query:
            return self.search_issues(repository_id=repository_id, query=query, limit=limit)
        return []

    # 21. find_similar_code
    def find_similar_code(
        self,
        repository_id: UUID,
        snippet_or_symbol: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Find similar symbols or code blocks across the repository."""
        return self.retriever.search_semantic(
            repository_id=repository_id,
            content_type="symbol",
            limit=limit,
        )

    # 22. find_similar_changes
    def find_similar_changes(
        self,
        repository_id: UUID,
        file_path: str,
        limit: int = 5,
    ) -> list[dict[str, Any]]:
        """Find commits or pull requests that modified similar files."""
        return self.retriever.search_semantic(
            repository_id=repository_id,
            content_type="commit",
            limit=limit,
        )

    # 23. get_history_timeline
    def get_history_timeline(
        self,
        repository_id: UUID,
        symbol_name: str | None = None,
        file_path: str | None = None,
        limit: int = 15,
    ) -> list[dict[str, Any]]:
        """Build chronological history timeline (commits, PRs, issues) for symbol/file."""
        timeline = []
        path = file_path
        if not path and symbol_name:
            symbols = self.find_symbol(repository_id, symbol_name)
            if symbols:
                path = symbols[0]["file_path"]

        if path:
            commits = self.search_commits(repository_id=repository_id, path=path, limit=limit)
            for c in commits:
                timeline.append({
                    "type": "commit",
                    "id": c["sha"],
                    "title": c["message"].splitlines()[0],
                    "author": c["author"],
                    "timestamp": c["date"],
                })

            prs = self.find_related_prs(repository_id=repository_id, file_path=path, limit=limit)
            for p in prs:
                timeline.append({
                    "type": "pull_request",
                    "id": str(p["number"]),
                    "title": p["title"],
                    "state": p["state"],
                    "timestamp": None,
                })

        timeline.sort(key=lambda x: x.get("timestamp") or "", reverse=True)
        return timeline[:limit]

    # 24. build_provenance_graph
    def build_provenance_graph(
        self,
        repository_id: UUID,
        symbol_name: str | None = None,
        file_path: str | None = None,
    ) -> dict[str, Any]:
        """Construct full provenance subgraph for symbol or file."""
        start_type = "file"
        start_id = file_path or ""
        if symbol_name:
            symbols = self.find_symbol(repository_id, symbol_name)
            if symbols:
                start_type = "symbol"
                start_id = symbols[0]["symbol_id"]

        edges = self.retriever.traverse_graph(
            repository_id=repository_id,
            start_type=start_type,
            start_id=start_id,
            max_depth=3,
        )
        return {
            "root": {"type": start_type, "id": start_id},
            "edge_count": len(edges),
            "edges": edges,
        }

    # 25. find_tests
    def find_tests(
        self,
        repository_id: UUID,
        symbol_name: str | None = None,
        file_path: str | None = None,
    ) -> list[dict[str, Any]]:
        """Locate test files and test functions that exercise a symbol or file."""
        tests = []
        if file_path:
            rels = (
                self.db.query(Relationship)
                .filter(
                    Relationship.repository_id == repository_id,
                    Relationship.relationship_type == RelationshipType.TESTED_BY,
                    Relationship.target_id.ilike(f"%{file_path}%"),
                )
                .all()
            )
            for r in rels:
                tests.append({"test_file": r.source_id, "confidence": r.confidence})

        basename = ""
        if file_path:
            basename = file_path.split("/")[-1].split(".")[0]
        elif symbol_name:
            basename = symbol_name

        if basename:
            test_files = (
                self.db.query(File)
                .filter(
                    File.repository_id == repository_id,
                    or_(
                        File.path.ilike(f"%test%{basename}%"),
                        File.path.ilike(f"%{basename}%test%"),
                        File.path.ilike(f"%{basename}spec%"),
                    ),
                )
                .limit(10)
                .all()
            )
            for tf in test_files:
                tests.append({
                    "test_file": tf.path,
                    "language": tf.language,
                    "confidence": 0.8,
                })

        return tests

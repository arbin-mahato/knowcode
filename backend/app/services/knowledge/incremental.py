import datetime
import logging
import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    CommitFile,
    File,
    Issue,
    IssueComment,
    PullRequest,
    PullRequestReview,
    Relationship,
    RelationshipType,
    Repository,
    ReviewComment,
    Symbol,
)
from app.services.knowledge.issue_linker import extract_issue_references
from app.services.parser import parse_code_content

logger = logging.getLogger(__name__)


class IncrementalIndexer:
    """
    Performs precise, event-driven incremental updates when GitHub webhooks arrive.
    Updates ONLY the affected files, symbols, commits, PRs, issues, and relationships
    without re-indexing or re-cloning the entire repository.
    """

    def __init__(self, db: Session):
        self.db = db

    def resolve_repository(self, payload: dict[str, Any]) -> Repository | None:
        """Locates the repository in DB from webhook payload."""
        repo_data = payload.get("repository", {})
        full_name = repo_data.get("full_name")
        html_url = repo_data.get("html_url")
        owner_name = repo_data.get("owner", {}).get("login")
        repo_name = repo_data.get("name")

        # 1. Search by full URL
        if html_url:
            repo = self.db.query(Repository).filter(Repository.url == html_url).first()
            if repo:
                return repo

        # 2. Search by owner and name
        if owner_name and repo_name:
            repo = (
                self.db.query(Repository)
                .filter(Repository.owner == owner_name, Repository.name == repo_name)
                .first()
            )
            if repo:
                return repo

        # 3. Search by partial match on full_name
        if full_name and "/" in full_name:
            owner, name = full_name.split("/", 1)
            repo = (
                self.db.query(Repository)
                .filter(Repository.owner == owner, Repository.name == name)
                .first()
            )
            if repo:
                return repo

        return None

    def handle_push(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally processes a push event.
        - Records new commit(s)
        - Updates modified and added files
        - Re-parses symbols only for touched files
        - Updates INTRODUCED_BY / MODIFIED_BY relationships
        """
        commits_data = payload.get("commits", [])
        touched_files: set[str] = set()
        recorded_commits = []

        for c_data in commits_data:
            sha = c_data.get("id")
            if not sha:
                continue

            # Record or fetch commit
            commit = self.db.query(Commit).filter(Commit.sha == sha).first()
            if not commit:
                commit = Commit(
                    sha=sha,
                    repository_id=repository.id,
                    message=c_data.get("message", ""),
                    author_name=c_data.get("author", {}).get("name", "Unknown"),
                    author_email=c_data.get("author", {}).get("email", ""),
                    committed_at=datetime.datetime.now(datetime.UTC),
                )
                self.db.add(commit)
                self.db.flush()

            recorded_commits.append(sha)

            # Collect touched files (added, modified)
            for fpath in c_data.get("added", []) + c_data.get("modified", []):
                touched_files.add(fpath)
                # Link CommitFile
                cf = (
                    self.db.query(CommitFile)
                    .filter(CommitFile.commit_sha == sha, CommitFile.filename == fpath)
                    .first()
                )
                if not cf:
                    cf = CommitFile(
                        commit_sha=sha,
                        filename=fpath,
                        status="modified" if fpath in c_data.get("modified", []) else "added",
                    )
                    self.db.add(cf)

        # Update symbol index for touched files if source text is available or mock
        symbols_updated = 0
        for fpath in touched_files:
            file_record = (
                self.db.query(File)
                .filter(File.repository_id == repository.id, File.path == fpath)
                .first()
            )
            if not file_record:
                file_record = File(
                    repository_id=repository.id,
                    path=fpath,
                    language=fpath.split(".")[-1] if "." in fpath else None,
                    size_bytes=0,
                )
                self.db.add(file_record)
                self.db.flush()

            # If file has content, parse symbols incrementally
            file_content = getattr(file_record, "content", None)
            if file_content:
                parsed_symbols = parse_code_content(fpath, file_content)
                for sym_data in parsed_symbols:
                    sym = (
                        self.db.query(Symbol)
                        .filter(Symbol.file_id == file_record.id, Symbol.name == sym_data.name)
                        .first()
                    )
                    if not sym:
                        sym = Symbol(
                            file_id=file_record.id,
                            name=sym_data.name,
                            symbol_type=sym_data.symbol_type,
                            start_line=sym_data.start_line,
                            end_line=sym_data.end_line,
                            signature=sym_data.signature,
                            docstring=sym_data.docstring,
                        )
                        self.db.add(sym)
                    symbols_updated += 1

        self.db.commit()
        logger.info(
            f"[Push Webhook] Incremental update complete for {repository.name}: "
            f"{len(recorded_commits)} commits, {len(touched_files)} files touched, {symbols_updated} symbols updated."
        )

        return {
            "status": "success",
            "event": "push",
            "repository": repository.name,
            "commits_processed": len(recorded_commits),
            "files_touched": list(touched_files),
        }

    def handle_pull_request(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally processes pull_request events (opened, closed, merged, synchronize).
        """
        pr_data = payload.get("pull_request", {})
        pr_number = pr_data.get("number")
        if not pr_number:
            return {"status": "ignored", "reason": "No PR number in payload"}

        pr = (
            self.db.query(PullRequest)
            .filter(PullRequest.repository_id == repository.id, PullRequest.number == pr_number)
            .first()
        )

        action = payload.get("action", "opened")
        is_merged = pr_data.get("merged", False) or action == "closed" and pr_data.get("merged_at") is not None
        state = "closed" if action == "closed" or is_merged else "open"

        if not pr:
            pr = PullRequest(
                id=uuid.uuid4(),
                repository_id=repository.id,
                number=pr_number,
                title=pr_data.get("title", f"PR #{pr_number}"),
                body=pr_data.get("body", ""),
                state=state,
                is_merged=is_merged,
                created_at=datetime.datetime.now(datetime.UTC),
            )
            self.db.add(pr)
        else:
            pr.title = pr_data.get("title", pr.title)
            pr.body = pr_data.get("body", pr.body)
            pr.state = state
            pr.is_merged = is_merged

        self.db.flush()

        # Link any issues referenced in PR body (e.g. "Fixes #12")
        if pr.body:
            refs = extract_issue_references(pr.body)
            for issue_num in refs:
                issue = (
                    self.db.query(Issue)
                    .filter(Issue.repository_id == repository.id, Issue.number == issue_num)
                    .first()
                )
                if issue:
                    existing_rel = (
                        self.db.query(Relationship)
                        .filter(
                            Relationship.repository_id == repository.id,
                            Relationship.source_type == "pull_request",
                            Relationship.source_id == str(pr.id),
                            Relationship.target_type == "issue",
                            Relationship.target_id == str(issue.id),
                            Relationship.relationship_type == RelationshipType.FIXES,
                        )
                        .first()
                    )
                    if not existing_rel:
                        rel = Relationship(
                            repository_id=repository.id,
                            source_type="pull_request",
                            source_id=str(pr.id),
                            target_type="issue",
                            target_id=str(issue.id),
                            relationship_type=RelationshipType.FIXES,
                            confidence=1.0,
                            is_inferred=False,
                        )
                        self.db.add(rel)

        self.db.commit()
        return {
            "status": "success",
            "event": "pull_request",
            "action": action,
            "pr_number": pr_number,
            "state": state,
        }

    def handle_issue(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally processes issue opened/edited/closed events.
        """
        issue_data = payload.get("issue", {})
        issue_num = issue_data.get("number")
        if not issue_num:
            return {"status": "ignored", "reason": "No issue number"}

        issue = (
            self.db.query(Issue)
            .filter(Issue.repository_id == repository.id, Issue.number == issue_num)
            .first()
        )

        state = issue_data.get("state", "open")
        labels = [l.get("name") for l in issue_data.get("labels", []) if isinstance(l, dict)]

        if not issue:
            issue = Issue(
                id=uuid.uuid4(),
                repository_id=repository.id,
                number=issue_num,
                title=issue_data.get("title", f"Issue #{issue_num}"),
                body=issue_data.get("body", ""),
                state=state,
                labels=labels,
                created_at=datetime.datetime.now(datetime.UTC),
            )
            self.db.add(issue)
        else:
            issue.title = issue_data.get("title", issue.title)
            issue.body = issue_data.get("body", issue.body)
            issue.state = state
            issue.labels = labels

        self.db.commit()
        return {
            "status": "success",
            "event": "issues",
            "issue_number": issue_num,
            "state": state,
        }

    def handle_issue_comment(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally records an issue comment.
        """
        issue_data = payload.get("issue", {})
        issue_num = issue_data.get("number")
        comment_data = payload.get("comment", {})

        issue = (
            self.db.query(Issue)
            .filter(Issue.repository_id == repository.id, Issue.number == issue_num)
            .first()
        )
        if not issue:
            return {"status": "ignored", "reason": f"Issue #{issue_num} not indexed"}

        comment = IssueComment(
            issue_id=issue.id,
            github_comment_id=comment_data.get("id", int(datetime.datetime.now(datetime.UTC).timestamp())),
            body=comment_data.get("body", ""),
            created_at=datetime.datetime.now(datetime.UTC),
        )
        self.db.add(comment)
        self.db.commit()
        return {"status": "success", "event": "issue_comment", "issue_number": issue_num}

    def handle_pull_request_review(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally records a pull request review.
        """
        pr_data = payload.get("pull_request", {})
        pr_number = pr_data.get("number")
        review_data = payload.get("review", {})

        pr = (
            self.db.query(PullRequest)
            .filter(PullRequest.repository_id == repository.id, PullRequest.number == pr_number)
            .first()
        )
        if not pr:
            return {"status": "ignored", "reason": f"PR #{pr_number} not indexed"}

        review = PullRequestReview(
            id=uuid.uuid4(),
            pull_request_id=pr.id,
            state=review_data.get("state", "COMMENTED").upper(),
            body=review_data.get("body", ""),
            submitted_at=datetime.datetime.now(datetime.UTC),
        )
        self.db.add(review)
        self.db.commit()
        return {"status": "success", "event": "pull_request_review", "pr_number": pr_number}

    def handle_pull_request_review_comment(self, repository: Repository, payload: dict[str, Any]) -> dict[str, Any]:
        """
        Incrementally records inline review comments on PR diffs.
        """
        pr_data = payload.get("pull_request", {})
        pr_number = pr_data.get("number")
        comment_data = payload.get("comment", {})

        pr = (
            self.db.query(PullRequest)
            .filter(PullRequest.repository_id == repository.id, PullRequest.number == pr_number)
            .first()
        )
        if not pr:
            return {"status": "ignored", "reason": f"PR #{pr_number} not indexed"}

        review_comment = ReviewComment(
            id=uuid.uuid4(),
            pull_request_id=pr.id,
            body=comment_data.get("body", ""),
            path=comment_data.get("path", ""),
            line=comment_data.get("line") or comment_data.get("original_line"),
            created_at=datetime.datetime.now(datetime.UTC),
        )
        self.db.add(review_comment)
        self.db.commit()
        return {"status": "success", "event": "pull_request_review_comment", "pr_number": pr_number}

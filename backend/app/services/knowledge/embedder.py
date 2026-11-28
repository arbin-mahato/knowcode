import hashlib
import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    Embedding,
    File,
    Issue,
    PullRequest,
    PullRequestReview,
    Symbol,
)

logger = logging.getLogger(__name__)


def generate_pseudo_embedding(text: str, dim: int = 1536) -> list[float]:
    """
    Generates a deterministic normalized unit vector of length `dim`
    derived from text content. This enables pgvector cosine queries
    consistently without mandatory third-party embedding API costs.
    """
    if not text:
        return [0.0] * dim

    vector = []
    chunk_size = max(1, len(text) // dim)
    for i in range(dim):
        sub = f"{i}:{text[i % len(text)]}:{text[:chunk_size]}"
        h = int(hashlib.md5(sub.encode("utf-8")).hexdigest(), 16)
        val = (h % 20000 - 10000) / 10000.0
        vector.append(val)

    magnitude = sum(x * x for x in vector) ** 0.5
    if magnitude > 0:
        vector = [x / magnitude for x in vector]
    return vector


class KnowledgeEmbedder:
    """
    Extracts and stores embedding knowledge representations for:
    - README & documentation
    - Source code & symbols
    - Commits & diff summaries
    - Pull requests & reviews
    - Issues & discussions
    - Tests
    """

    def __init__(self, db: Session):
        self.db = db

    def embed_repository_knowledge(self, repository_id: UUID) -> dict[str, int]:
        """
        Embeds repository knowledge across all entities.
        Returns a dictionary of counts per content_type.
        """
        counts: dict[str, int] = {
            "readme": 0,
            "doc": 0,
            "symbol": 0,
            "source_code": 0,
            "commit": 0,
            "pull_request": 0,
            "review": 0,
            "issue": 0,
            "test": 0,
        }

        # 1. Embed Files (README, Docs, Tests, Code)
        files = self.db.query(File).filter_by(repository_id=repository_id).all()
        for f in files:
            p_lower = f.path.lower()
            if "readme" in p_lower:
                ctype = "readme"
            elif any(d in p_lower for d in ["doc", "docs", "documentation", ".rst"]):
                ctype = "doc"
            elif any(t in p_lower for t in ["test", "tests", "_test", "spec"]):
                ctype = "test"
            else:
                ctype = "source_code"

            content_text = f"File: {f.path} ({f.language or 'unknown'})\nSize: {f.size_bytes} bytes"
            metadata: dict[str, Any] = {
                "repository_id": str(repository_id),
                "content_type": ctype,
                "file_path": f.path,
                "symbol": None,
                "commit_sha": None,
                "issue_number": None,
                "pr_number": None,
                "author": None,
                "timestamp": datetime.now(UTC).isoformat(),
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type=ctype,
                entity_id=str(f.id),
                content=content_text[:4000],
                metadata=metadata,
            )
            counts[ctype] += 1

        # 2. Embed Symbols
        symbols = (
            self.db.query(Symbol)
            .join(File, Symbol.file_id == File.id)
            .filter(File.repository_id == repository_id)
            .all()
        )
        for s in symbols:
            s_file = self.db.query(File).filter_by(id=s.file_id).first()
            file_path = s_file.path if s_file else ""
            content_text = (
                f"Symbol: {s.name} ({s.symbol_type})\n"
                f"File: {file_path} (Lines {s.start_line}-{s.end_line})\n"
                f"Signature: {s.signature or ''}\n"
                f"Docstring: {s.docstring or ''}\n\n"
                f"Code:\n{s.code_content or ''}"
            )
            metadata = {
                "repository_id": str(repository_id),
                "content_type": "symbol",
                "file_path": file_path,
                "symbol": s.name,
                "commit_sha": None,
                "issue_number": None,
                "pr_number": None,
                "author": None,
                "timestamp": datetime.now(UTC).isoformat(),
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type="symbol",
                entity_id=str(s.id),
                content=content_text[:4000],
                metadata=metadata,
            )
            counts["symbol"] += 1

        # 3. Embed Commits
        commits = self.db.query(Commit).filter_by(repository_id=repository_id).all()
        for c in commits:
            content_text = f"Commit: {c.sha}\nAuthor: {c.author_name}\nDate: {c.committed_at}\n\n{c.message}"
            metadata = {
                "repository_id": str(repository_id),
                "content_type": "commit",
                "file_path": None,
                "symbol": None,
                "commit_sha": c.sha,
                "issue_number": None,
                "pr_number": None,
                "author": c.author_name,
                "timestamp": c.committed_at.isoformat() if c.committed_at else None,
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type="commit",
                entity_id=c.sha,
                content=content_text[:3000],
                metadata=metadata,
            )
            counts["commit"] += 1

        # 4. Embed Pull Requests
        prs = self.db.query(PullRequest).filter_by(repository_id=repository_id).all()
        for p in prs:
            content_text = f"Pull Request #{p.number}: {p.title}\nState: {p.state}\nMerged: {p.is_merged}\n\n{p.body or ''}"
            metadata = {
                "repository_id": str(repository_id),
                "content_type": "pull_request",
                "file_path": None,
                "symbol": None,
                "commit_sha": None,
                "issue_number": None,
                "pr_number": p.number,
                "author": None,
                "timestamp": p.created_at.isoformat() if p.created_at else None,
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type="pull_request",
                entity_id=str(p.id),
                content=content_text[:3000],
                metadata=metadata,
            )
            counts["pull_request"] += 1

        # 5. Embed Reviews
        reviews = (
            self.db.query(PullRequestReview)
            .join(PullRequest, PullRequestReview.pull_request_id == PullRequest.id)
            .filter(PullRequest.repository_id == repository_id)
            .all()
        )
        for r in reviews:
            pr = self.db.query(PullRequest).filter_by(id=r.pull_request_id).first()
            pr_num = pr.number if pr else None
            content_text = f"PR #{pr_num} Review by {r.reviewer_name}: State {r.state}\n\n{r.body or ''}"
            metadata = {
                "repository_id": str(repository_id),
                "content_type": "review",
                "file_path": None,
                "symbol": None,
                "commit_sha": None,
                "issue_number": None,
                "pr_number": pr_num,
                "author": r.reviewer_name,
                "timestamp": r.submitted_at.isoformat() if r.submitted_at else None,
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type="review",
                entity_id=str(r.id),
                content=content_text[:3000],
                metadata=metadata,
            )
            counts["review"] += 1

        # 6. Embed Issues
        issues = self.db.query(Issue).filter_by(repository_id=repository_id).all()
        for i in issues:
            content_text = f"Issue #{i.number}: {i.title}\nState: {i.state}\n\n{i.body or ''}"
            metadata = {
                "repository_id": str(repository_id),
                "content_type": "issue",
                "file_path": None,
                "symbol": None,
                "commit_sha": None,
                "issue_number": i.number,
                "pr_number": None,
                "author": None,
                "timestamp": i.created_at.isoformat() if i.created_at else None,
                "source_url": None,
            }
            self._save_embedding(
                repository_id=repository_id,
                content_type="issue",
                entity_id=str(i.id),
                content=content_text[:3000],
                metadata=metadata,
            )
            counts["issue"] += 1

        self.db.commit()
        return counts

    def _save_embedding(
        self,
        repository_id: UUID,
        content_type: str,
        entity_id: str,
        content: str,
        metadata: dict[str, Any],
    ) -> None:
        """Helper to create or update an embedding record."""
        existing = (
            self.db.query(Embedding)
            .filter_by(repository_id=repository_id, content_type=content_type, entity_id=entity_id)
            .first()
        )
        vector = generate_pseudo_embedding(content)
        if existing:
            existing.content = content
            existing.embedding = vector
            existing.metadata_json = metadata
        else:
            emb = Embedding(
                repository_id=repository_id,
                content_type=content_type,
                entity_id=entity_id,
                content=content,
                embedding=vector,
                metadata_json=metadata,
            )
            self.db.add(emb)

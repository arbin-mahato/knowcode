import logging
from typing import Any
from uuid import UUID

from sqlalchemy import desc, or_
from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    Embedding,
    File,
    Issue,
    PullRequest,
    Relationship,
    Symbol,
)

logger = logging.getLogger(__name__)


class HybridRetriever:
    """
    Multi-faceted retrieval combining:
    1. Keyword & pattern search
    2. Metadata filtering (language, path, author)
    3. Semantic vector retrieval (via pgvector Embedding table)
    4. Graph relationship traversal
    """

    def __init__(self, db: Session):
        self.db = db

    def search_keywords(self, repository_id: UUID, query: str, limit: int = 15) -> dict[str, list[dict[str, Any]]]:
        """Search across symbols, files, commits, issues, and PRs."""
        q = f"%{query}%"

        # 1. Symbols
        symbols = (
            self.db.query(Symbol)
            .join(File, Symbol.file_id == File.id)
            .filter(File.repository_id == repository_id, Symbol.name.ilike(q))
            .limit(limit)
            .all()
        )

        # 2. Files
        files = (
            self.db.query(File)
            .filter(File.repository_id == repository_id, File.path.ilike(q))
            .limit(limit)
            .all()
        )

        # 3. Commits
        commits = (
            self.db.query(Commit)
            .filter(
                Commit.repository_id == repository_id,
                or_(Commit.message.ilike(q), Commit.author_name.ilike(q)),
            )
            .order_by(desc(Commit.committed_at))
            .limit(limit)
            .all()
        )

        # 4. Issues
        issues = (
            self.db.query(Issue)
            .filter(
                Issue.repository_id == repository_id,
                or_(Issue.title.ilike(q), Issue.body.ilike(q)),
            )
            .limit(limit)
            .all()
        )

        # 5. Pull Requests
        prs = (
            self.db.query(PullRequest)
            .filter(
                PullRequest.repository_id == repository_id,
                or_(PullRequest.title.ilike(q), PullRequest.body.ilike(q)),
            )
            .limit(limit)
            .all()
        )

        return {
            "symbols": [
                {
                    "id": str(s.id),
                    "name": s.name,
                    "type": s.symbol_type,
                    "signature": s.signature,
                    "lines": f"{s.start_line}-{s.end_line}",
                }
                for s in symbols
            ],
            "files": [{"id": str(f.id), "path": f.path, "language": f.language} for f in files],
            "commits": [
                {"sha": c.sha, "message": c.message.splitlines()[0], "author": c.author_name, "date": c.committed_at.isoformat()}
                for c in commits
            ],
            "issues": [{"number": i.number, "title": i.title, "state": i.state} for i in issues],
            "pull_requests": [{"number": p.number, "title": p.title, "state": p.state, "merged": p.is_merged} for p in prs],
        }

    def search_semantic(
        self,
        repository_id: UUID,
        query_vector: list[float] | None = None,
        content_type: str | None = None,
        limit: int = 10,
    ) -> list[dict[str, Any]]:
        """
        Performs vector similarity search when query_vector is available,
        or fallback text matching on the embeddings table.
        """
        query = self.db.query(Embedding).filter(Embedding.repository_id == repository_id)
        if content_type:
            query = query.filter(Embedding.content_type == content_type)

        if query_vector is not None and hasattr(Embedding, "embedding"):
            try:
                # pgvector cosine distance: Embedding.embedding.cosine_distance(query_vector)
                query = query.order_by(Embedding.embedding.cosine_distance(query_vector))
            except Exception as e:
                logger.warning(f"Vector search falling back to text order: {e}")

        embeddings = query.limit(limit).all()
        return [
            {
                "id": str(e.id),
                "content_type": e.content_type,
                "entity_id": e.entity_id,
                "content": e.content[:300],
                "metadata": e.metadata_json,
            }
            for e in embeddings
        ]

    def traverse_graph(
        self,
        repository_id: UUID,
        start_type: str,
        start_id: str,
        max_depth: int = 3,
    ) -> list[dict[str, Any]]:
        """
        Traverses connected relationships from a starting entity.
        Returns all visited nodes and relationship edges.
        """
        visited_nodes: set[tuple[str, str]] = set()
        queue = [(start_type, start_id, 0)]
        results = []

        while queue:
            curr_type, curr_id, depth = queue.pop(0)
            if (curr_type, curr_id) in visited_nodes or depth >= max_depth:
                continue
            visited_nodes.add((curr_type, curr_id))

            # Forward edges
            fwd = (
                self.db.query(Relationship)
                .filter_by(
                    repository_id=repository_id,
                    source_type=curr_type,
                    source_id=curr_id,
                )
                .all()
            )
            for r in fwd:
                results.append({
                    "source": f"{r.source_type}:{r.source_id}",
                    "target": f"{r.target_type}:{r.target_id}",
                    "relationship": r.relationship_type.value,
                    "confidence": r.confidence,
                    "is_inferred": r.is_inferred,
                })
                if (r.target_type, r.target_id) not in visited_nodes:
                    queue.append((r.target_type, r.target_id, depth + 1))

            # Reverse edges
            rev = (
                self.db.query(Relationship)
                .filter_by(
                    repository_id=repository_id,
                    target_type=curr_type,
                    target_id=curr_id,
                )
                .all()
            )
            for r in rev:
                results.append({
                    "source": f"{r.source_type}:{r.source_id}",
                    "target": f"{r.target_type}:{r.target_id}",
                    "relationship": r.relationship_type.value,
                    "confidence": r.confidence,
                    "is_inferred": r.is_inferred,
                })
                if (r.source_type, r.source_id) not in visited_nodes:
                    queue.append((r.source_type, r.source_id, depth + 1))

        return results

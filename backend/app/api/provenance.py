from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.all_models import Commit, File, Issue, PullRequest, Relationship, Repository, Symbol
from app.services.graph.builder import ProvenanceGraphBuilder

router = APIRouter(prefix="/repositories", tags=["Provenance & History"])
graph_router = APIRouter(prefix="/graph", tags=["Provenance & History"])


@graph_router.get("/{id}/provenance")
async def get_repository_provenance(id: UUID, db: AsyncSession = Depends(get_db)):
    """Return persisted graph records only; never synthesize entities."""
    if not await db.scalar(select(Repository.id).where(Repository.id == id)):
        raise HTTPException(status_code=404, detail="Repository not found")
    files = (await db.execute(select(File).where(File.repository_id == id))).scalars().all()
    symbols = (await db.execute(select(Symbol).join(File).where(File.repository_id == id))).scalars().all()
    commits = (await db.execute(select(Commit).where(Commit.repository_id == id))).scalars().all()
    issues = (await db.execute(select(Issue).where(Issue.repository_id == id))).scalars().all()
    prs = (await db.execute(select(PullRequest).where(PullRequest.repository_id == id))).scalars().all()
    rels = (await db.execute(select(Relationship).where(Relationship.repository_id == id))).scalars().all()
    nodes = (
        [{"id": str(f.id), "label": f.path, "type": "file", "path": f.path, "language": f.language} for f in files]
        + [
            {
                "id": str(s.id),
                "label": s.name,
                "type": "symbol",
                "name": s.name,
                "symbol_type": s.symbol_type,
                "signature": s.signature,
                "start_line": s.start_line,
                "end_line": s.end_line,
                "file_id": str(s.file_id),
            }
            for s in symbols
        ]
        + [{"id": c.sha, "label": f"{c.sha[:7]}: {c.message.splitlines()[0][:35]}", "type": "commit", "sha": c.sha, "author": c.author_name, "message": c.message} for c in commits]
        + [{"id": str(i.id), "label": f"Issue #{i.number}: {i.title[:35]}", "type": "issue", "number": i.number, "title": i.title, "state": i.state} for i in issues]
        + [{"id": str(p.id), "label": f"PR #{p.number}: {p.title[:35]}", "type": "pull_request", "number": p.number, "title": p.title, "state": p.state} for p in prs]
    )
    edges = [
        {
            "id": str(r.id),
            "source": r.source_id,
            "target": r.target_id,
            "source_id": r.source_id,
            "target_id": r.target_id,
            "relationship_type": r.relationship_type.value,
            "label": r.relationship_type.value.lower(),
        }
        for r in rels
    ]
    return {"nodes": nodes, "edges": edges, "stats": {"nodes_count": len(nodes), "edges_count": len(edges)}}


@router.get("/{id}/provenance/{symbol_id}")
async def get_symbol_provenance_graph(
    id: UUID,
    symbol_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve provenance graph (nodes, edges, metadata, URLs) for a symbol:
    Issue -> PR -> Commit -> File -> Symbol -> Tests
    """
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    symbol = await db.scalar(select(Symbol.id).where(Symbol.id == symbol_id))
    if not symbol:
        raise HTTPException(status_code=404, detail="Symbol not found")

    # Run graph builder using synchronous session helper for SQLAlchemy relations
    async with db.begin():
        # Execute query via sync engine runner in threadpool or run_sync
        def _build_sync(session):
            builder = ProvenanceGraphBuilder(session)
            return builder.build_symbol_provenance(id, symbol_id)

        graph_data = await db.run_sync(_build_sync)
        return graph_data


@router.get("/{id}/timeline/{symbol_id}")
async def get_symbol_timeline(
    id: UUID,
    symbol_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    """
    Retrieve chronological history timeline of changes touching a symbol:
    introduced, modified, bug fix, refactor, test change with commit & PR metadata.
    """
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    symbol = await db.scalar(select(Symbol.id).where(Symbol.id == symbol_id))
    if not symbol:
        raise HTTPException(status_code=404, detail="Symbol not found")

    def _build_timeline(session):
        builder = ProvenanceGraphBuilder(session)
        return builder.build_symbol_timeline(id, symbol_id)

    timeline_data = await db.run_sync(_build_timeline)
    return {"symbol_id": str(symbol_id), "timeline": timeline_data}

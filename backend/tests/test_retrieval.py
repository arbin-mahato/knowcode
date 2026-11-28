import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.all_models import (
    Base,
    Commit,
    File,
    Issue,
    PullRequest,
    Relationship,
    RelationshipType,
    Repository,
    Symbol,
)
from app.services.knowledge.embedder import KnowledgeEmbedder, generate_pseudo_embedding
from app.services.retrieval.retriever import HybridRetriever


@pytest.fixture
def retrieval_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_pseudo_embedding_generation():
    v1 = generate_pseudo_embedding("def sortRecords(): return sorted(records)")
    assert len(v1) == 1536
    # Magnitude of normalized unit vector should be ~ 1.0
    mag = sum(x * x for x in v1) ** 0.5
    assert abs(mag - 1.0) < 1e-4

    # Empty text returns zero vector
    v_empty = generate_pseudo_embedding("")
    assert len(v_empty) == 1536
    assert all(x == 0.0 for x in v_empty)


def test_knowledge_embedder_and_hybrid_retriever(retrieval_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/facebook/react",
        owner="facebook",
        name="react",
        default_branch="main",
    )
    retrieval_db.add(repo)
    retrieval_db.flush()

    # Add File & Symbol
    f = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="src/sort.py",
        language="python",
    )
    retrieval_db.add(f)
    retrieval_db.flush()

    s = Symbol(
        id=uuid.uuid4(),
        file_id=f.id,
        name="sortRecords",
        symbol_type="function",
        start_line=1,
        end_line=2,
        signature="def sortRecords(records)",
        code_content="def sortRecords(records):\n    return sorted(records)\n",
    )
    retrieval_db.add(s)

    # Add Commit
    c = Commit(
        sha="a1b2c3d4e5f67890",
        repository_id=repo.id,
        message="feat: add sortRecords implementation",
        author_name="Alice",
        author_email="alice@test.com",
        committed_at=datetime.now(UTC),
    )
    retrieval_db.add(c)

    # Add Issue & PR
    iss = Issue(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=42,
        title="Unsorted records bug",
        body="Records should be sorted alphabetically",
        state="closed",
        created_at=datetime.now(UTC),
    )
    retrieval_db.add(iss)

    pr = PullRequest(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=101,
        title="Fix sorting with sortRecords",
        body="Implements sortRecords to resolve #42",
        state="closed",
        is_merged=True,
        created_at=datetime.now(UTC),
    )
    retrieval_db.add(pr)

    # Add Relationship Edge
    rel = Relationship(
        id=uuid.uuid4(),
        repository_id=repo.id,
        source_type="symbol",
        source_id=str(s.id),
        target_type="commit",
        target_id=c.sha,
        relationship_type=RelationshipType.MODIFIED_BY,
        confidence=1.0,
        is_inferred=False,
    )
    retrieval_db.add(rel)
    retrieval_db.commit()

    # 1. Test Knowledge Embedder
    embedder = KnowledgeEmbedder(retrieval_db)
    counts = embedder.embed_repository_knowledge(repo.id)
    assert counts["symbol"] >= 1
    assert counts["commit"] >= 1
    assert counts["issue"] >= 1
    assert counts["pull_request"] >= 1

    # 2. Test Hybrid Retriever Keyword Search
    retriever = HybridRetriever(retrieval_db)
    res = retriever.search_keywords(repo.id, "sortRecords")
    assert len(res["symbols"]) >= 1
    assert res["symbols"][0]["name"] == "sortRecords"
    assert len(res["commits"]) >= 1
    assert res["commits"][0]["sha"] == "a1b2c3d4e5f67890"
    assert len(res["pull_requests"]) >= 1
    assert res["pull_requests"][0]["number"] == 101

    # 3. Test Graph Traversal
    edges = retriever.traverse_graph(repo.id, start_type="symbol", start_id=str(s.id), max_depth=2)
    assert len(edges) >= 1
    assert edges[0]["relationship"].upper() == "MODIFIED_BY"
    assert edges[0]["target"] == f"commit:{c.sha}"

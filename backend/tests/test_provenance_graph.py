import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.all_models import (
    Base,
    Commit,
    CommitFile,
    File,
    Issue,
    PullRequest,
    PullRequestReview,
    Repository,
    Symbol,
)
from app.services.graph.builder import ProvenanceGraphBuilder
from app.services.knowledge.diff_analyzer import patch_touches_line_range
from app.services.knowledge.issue_linker import (
    extract_closing_issue_references,
    extract_issue_references,
)
from app.services.knowledge.linker import KnowledgeLinker


def test_issue_reference_extraction():
    text1 = "Resolves #241 and fixes #263, also references GH-99"
    closing = extract_closing_issue_references(text1)
    all_refs = extract_issue_references(text1)

    assert 241 in closing
    assert 263 in closing
    assert 99 in all_refs
    assert 241 in all_refs


def test_patch_line_range_intersection():
    patch = "@@ -10,5 +15,10 @@\n+added line\n"
    # Overlapping ranges
    assert patch_touches_line_range(patch, 15, 20) is True
    assert patch_touches_line_range(patch, 18, 30) is True

    # Non-overlapping range
    assert patch_touches_line_range(patch, 1, 10) is False
    assert patch_touches_line_range(patch, 50, 60) is False


@pytest.fixture
def graph_test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)


def test_knowledge_linker_and_provenance_graph(graph_test_db):
    session = graph_test_db
    repo_id = uuid.uuid4()

    # 1. Create Repository
    repo = Repository(
        id=repo_id,
        url="https://github.com/company/project",
        owner="company",
        name="project",
    )
    session.add(repo)

    # 2. Create Issue #241
    issue = Issue(
        id=uuid.uuid4(),
        repository_id=repo_id,
        number=241,
        title="Unsorted records in pagination response",
        body="Records should be sorted before slicing",
        created_at=datetime.now(UTC),
    )
    session.add(issue)

    # 3. Create PR #263 referencing Fixes #241
    pr = PullRequest(
        id=uuid.uuid4(),
        repository_id=repo_id,
        number=263,
        title="Sort records before pagination",
        body="This PR fixes #241 by introducing sortRecords()",
        is_merged=True,
        created_at=datetime.now(UTC),
    )
    session.add(pr)

    # 4. Create Review for PR
    rev = PullRequestReview(
        id=uuid.uuid4(),
        pull_request_id=pr.id,
        reviewer_name="senior_dev",
        state="APPROVED",
        body="Looks great, verified sorting logic",
    )
    session.add(rev)

    # 5. Create Commit abc1234
    commit = Commit(
        sha="abc1234567890",
        repository_id=repo_id,
        author_name="Alice Contributor",
        author_email="alice@example.com",
        committed_at=datetime.now(UTC),
        message="feat: sort records before pagination (fixes #241)",
        pull_request_id=pr.id,
    )
    session.add(commit)

    # 6. Create File sort.ts
    code_file = File(
        id=uuid.uuid4(),
        repository_id=repo_id,
        path="src/sort.ts",
        language="TypeScript",
    )
    session.add(code_file)

    # 7. Create Test File sort.test.ts
    test_file = File(
        id=uuid.uuid4(),
        repository_id=repo_id,
        path="src/sort.test.ts",
        language="TypeScript",
    )
    session.add(test_file)

    # 8. Create Symbol sortRecords() in sort.ts (lines 10-30)
    symbol = Symbol(
        id=uuid.uuid4(),
        file_id=code_file.id,
        name="sortRecords",
        symbol_type="function",
        signature="function sortRecords(records: any[])",
        start_line=10,
        end_line=30,
    )
    session.add(symbol)

    # 9. Create CommitFile touching lines 10-30
    commit_file = CommitFile(
        commit_sha=commit.sha,
        file_id=code_file.id,
        filename="src/sort.ts",
        patch="@@ -1,1 +10,25 @@\n+export function sortRecords() {}\n",
    )
    session.add(commit_file)
    session.commit()

    # Link Knowledge Graph
    linker = KnowledgeLinker(session)
    count = linker.link_repository(repo_id)
    assert count > 0

    # Build Provenance Graph
    builder = ProvenanceGraphBuilder(session)
    graph = builder.build_symbol_provenance(repo_id, symbol.id)

    assert "nodes" in graph
    assert "edges" in graph
    assert len(graph["nodes"]) >= 4  # Symbol, File, Commit, PR, Issue, Review

    node_types = {n["type"] for n in graph["nodes"]}
    assert "Function" in node_types
    assert "File" in node_types
    assert "Commit" in node_types
    assert "PullRequest" in node_types
    assert "Issue" in node_types
    assert "Review" in node_types

    # Build Timeline
    timeline = builder.build_symbol_timeline(repo_id, symbol.id)
    assert len(timeline) >= 1
    assert timeline[0]["commit_sha"] == "abc1234567890"
    assert timeline[0]["pull_request"]["number"] == 263
    assert timeline[0]["issue"]["number"] == 241

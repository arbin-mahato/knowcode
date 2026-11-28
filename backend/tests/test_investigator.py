import uuid
from datetime import UTC, datetime
from unittest.mock import patch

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
    PullRequestFile,
    PullRequestReview,
    Relationship,
    RelationshipType,
    Repository,
    Symbol,
)
from app.services.agent.groq_client import GroqClient
from app.services.agent.investigator import RepositoryInvestigator


@pytest.fixture
def agent_test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.mark.asyncio
async def test_investigator_grounding_and_workflow(agent_test_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/testcorp/project-alpha",
        owner="testcorp",
        name="project-alpha",
        default_branch="main",
    )
    agent_test_db.add(repo)
    agent_test_db.flush()

    # Create file and symbol for sortRecords
    f = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="src/record_processor.py",
        language="python",
    )
    agent_test_db.add(f)
    agent_test_db.flush()

    s = Symbol(
        id=uuid.uuid4(),
        file_id=f.id,
        name="sortRecords",
        symbol_type="function",
        start_line=1,
        end_line=3,
        signature="def sortRecords(items)",
        docstring="Sort items safely.",
        code_content="def sortRecords(items):\n    \"\"\"Sort items safely.\"\"\"\n    return sorted(items)\n",
    )
    pr = PullRequest(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=88,
        title="Fix out-of-order records",
        body="Introduces sortRecords() to guarantee deterministic order",
        state="closed",
        is_merged=True,
        created_at=datetime.now(UTC),
    )
    agent_test_db.add(pr)
    agent_test_db.flush()

    c = Commit(
        sha="998877665544aabb",
        repository_id=repo.id,
        pull_request_id=pr.id,
        message="fix: prevent out-of-order records in pipeline (#88)",
        author_name="Alice Engine",
        author_email="alice@engine.com",
        committed_at=datetime.now(UTC),
    )
    agent_test_db.add(c)
    agent_test_db.flush()

    cf = CommitFile(
        id=uuid.uuid4(),
        commit_sha=c.sha,
        filename="src/record_processor.py",
        status="modified",
        additions=10,
        deletions=0,
        patch="@@ -1,2 +1,3 @@\n+def sortRecords(items):",
    )
    prf = PullRequestFile(
        id=uuid.uuid4(),
        pull_request_id=pr.id,
        filename="src/record_processor.py",
        status="modified",
        additions=10,
        deletions=0,
    )
    rev = PullRequestReview(
        id=uuid.uuid4(),
        pull_request_id=pr.id,
        reviewer_name="bob-reviewer",
        state="APPROVED",
        body="Crucial fix for data consistency.",
    )
    iss = Issue(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=70,
        title="Pipeline records disorder",
        body="Records arrive disordered without sort.",
        state="closed",
        created_at=datetime.now(UTC),
    )
    rel_fix = Relationship(
        id=uuid.uuid4(),
        repository_id=repo.id,
        source_type="pull_request",
        source_id="88",
        target_type="issue",
        target_id="70",
        relationship_type=RelationshipType.FIXES,
    )
    agent_test_db.add_all([s, cf, prf, rev, iss, rel_fix])
    agent_test_db.commit()

    investigator = RepositoryInvestigator(agent_test_db)
    result = await investigator.investigate(
        repository_id=repo.id,
        question="Why does sortRecords() exist?",
        context={"symbol_name": "sortRecords"},
    )

    # 1. Verify 10-step trace
    expected_trace_steps = [
        "Understanding request",
        "Finding function",
        "Reading current implementation",
        "Searching history",
        "Finding commits",
        "Finding PR",
        "Finding issue",
        "Checking reviews",
        "Finding tests",
        "Preparing answer",
    ]
    trace_names = [t["step"] for t in result["trace"]]
    for step in expected_trace_steps:
        assert step in trace_names

    # 2. Verify Structured Sections
    sections = result["sections"]
    required_sections = [
        "what_it_does",
        "why_it_exists",
        "history",
        "related_code",
        "related_commits",
        "related_prs",
        "related_issues",
        "review_context",
        "what_to_know_before_editing",
        "evidence",
    ]
    for sec in required_sections:
        assert sec in sections
        assert len(sections[sec]) > 0

    # 3. Grounding checks in deterministic synthesis
    assert "sortRecords" in result["answer"]
    assert "[VERIFIED FACT]" in result["answer"]
    assert "[INFERENCE]" in result["answer"]

    # 4. Evidence Verification
    assert len(result["evidence"]["symbols"]) >= 1
    assert result["evidence"]["symbols"][0]["name"] == "sortRecords"
    assert len(result["evidence"]["commits"]) >= 1
    assert result["evidence"]["commits"][0]["sha"] == "998877665544aabb"
    assert len(result["evidence"]["pull_requests"]) >= 1
    assert result["evidence"]["pull_requests"][0]["number"] == 88

    # 5. Verify Caching
    cached_result = await investigator.investigate(
        repository_id=repo.id,
        question="Why does sortRecords() exist?",
        context={"symbol_name": "sortRecords"},
    )
    assert cached_result["cached"] is True


@pytest.mark.asyncio
async def test_missing_evidence_grounding(agent_test_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/emptyorg/emptyrepo",
        owner="emptyorg",
        name="emptyrepo",
        default_branch="main",
    )
    agent_test_db.add(repo)
    agent_test_db.commit()

    investigator = RepositoryInvestigator(agent_test_db)
    result = await investigator.investigate(
        repository_id=repo.id,
        question="Why does nonexistentMethod() exist?",
    )

    # When no records exist, it must strictly state that it couldn't verify from repository
    assert "I couldn't verify this from the repository" in result["answer"]


@pytest.mark.asyncio
async def test_groq_client_rate_limit_and_error_handling():
    from unittest.mock import MagicMock
    client = GroqClient(api_key="gsk_mock_api_key")

    # Mock 429 Rate Limit retry behavior
    with patch("httpx.AsyncClient.post") as mock_post:
        # Simulate 429 response then success
        resp_429 = MagicMock()
        resp_429.status_code = 429
        resp_429.headers = {"Retry-After": "0"}

        resp_200 = MagicMock()
        resp_200.status_code = 200
        resp_200.json.return_value = {
            "choices": [{"message": {"content": "### WHAT IT DOES\n[VERIFIED FACT] Checked."}}]
        }

        mock_post.side_effect = [resp_429, resp_200]

        res = await client.complete(messages=[{"role": "user", "content": "hello"}], retries=1)
        assert "### WHAT IT DOES" in res

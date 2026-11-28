import uuid

from app.models.all_models import (
    Base,
    JobStatus,
    JobType,
    Relationship,
    RelationshipType,
    Repository,
    RepositoryAnalysisJob,
    RepositoryStatus,
)


def test_models_metadata_and_tables():
    """Verify that all required tables are mapped in Base.metadata."""
    expected_tables = {
        "repositories",
        "branches",
        "files",
        "symbols",
        "commits",
        "commit_files",
        "issues",
        "issue_comments",
        "pull_requests",
        "pull_request_files",
        "pull_request_reviews",
        "review_comments",
        "contributors",
        "contributor_journeys",
        "relationships",
        "embeddings",
        "repository_analysis_jobs",
        "agent_sessions",
        "agent_messages",
        "insights",
        "recommendations",
    }
    registered_tables = set(Base.metadata.tables.keys())
    for table in expected_tables:
        assert table in registered_tables, f"Missing table: {table}"


def test_repository_model_instantiation():
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/facebook/react",
        owner="facebook",
        name="react",
        default_branch="main",
        status=RepositoryStatus.NOT_INDEXED,
    )
    assert repo.owner == "facebook"
    assert repo.name == "react"
    assert repo.status == RepositoryStatus.NOT_INDEXED


def test_relationship_types_support():
    """Verify all 10 required relationship types exist and handle inferred flag."""
    expected_types = [
        "INTRODUCED_BY",
        "MODIFIED_BY",
        "FIXES",
        "REFERENCES",
        "TOUCHES",
        "REVIEWED_IN",
        "RELATED_TO",
        "DEPENDS_ON",
        "TESTED_BY",
        "SIMILAR_TO",
    ]
    for rel_name in expected_types:
        assert hasattr(RelationshipType, rel_name)

    rel = Relationship(
        repository_id=uuid.uuid4(),
        source_type="symbol",
        source_id="sortRecords",
        target_type="commit",
        target_id="abc1234",
        relationship_type=RelationshipType.INTRODUCED_BY,
        is_inferred=False,
        confidence=1.0,
    )
    assert rel.relationship_type == RelationshipType.INTRODUCED_BY
    assert rel.is_inferred is False


def test_job_model_statuses():
    """Verify job model supports all required statuses."""
    assert JobStatus.QUEUED.value == "QUEUED"
    assert JobStatus.RUNNING.value == "RUNNING"
    assert JobStatus.COMPLETED.value == "COMPLETED"
    assert JobStatus.FAILED.value == "FAILED"

    job = RepositoryAnalysisJob(
        repository_id=uuid.uuid4(),
        job_type=JobType.INGESTION,
        status=JobStatus.QUEUED,
        progress_pct=0,
    )
    assert job.status == JobStatus.QUEUED

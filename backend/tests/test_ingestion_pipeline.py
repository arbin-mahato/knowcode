import uuid
from unittest.mock import AsyncMock, MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.all_models import (
    Base,
    Commit,
    Contributor,
    File,
    Issue,
    JobStatus,
    PullRequest,
    Repository,
    RepositoryAnalysisJob,
    RepositoryStatus,
)
from app.services.ingestion import IngestionPipeline


@pytest.fixture
def sync_test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    Base.metadata.drop_all(engine)


@pytest.mark.asyncio
async def test_ingestion_pipeline_end_to_end(sync_test_db):
    session = sync_test_db

    # Create Repo and Job in DB
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/mockowner/mockrepo",
        owner="mockowner",
        name="mockrepo",
        default_branch="main",
        status=RepositoryStatus.QUEUED,
    )
    session.add(repo)

    job = RepositoryAnalysisJob(
        id=uuid.uuid4(),
        repository_id=repo.id,
        status=JobStatus.QUEUED,
    )
    session.add(job)
    session.commit()

    # Mock GitHub Client responses
    mock_gh = MagicMock()
    mock_gh.get_repository_metadata = AsyncMock(return_value={
        "description": "Mocked test repository",
        "default_branch": "main",
    })
    mock_gh.get_branches = AsyncMock(return_value=[
        {"name": "main", "commit": {"sha": "sha_main"}}
    ])
    mock_gh.get_tree = AsyncMock(return_value=[
        {"path": "src/app.py", "type": "blob", "size": 1024},
        {"path": "README.md", "type": "blob", "size": 500},
    ])
    mock_gh.get_commits = AsyncMock(return_value=[
        {
            "sha": "sha_commit_1",
            "commit": {
                "author": {"name": "Alice Developer", "email": "alice@example.com", "date": "2026-09-20T10:00:00Z"},
                "message": "Initial commit with app.py",
            },
            "author": {"login": "alice_dev", "avatar_url": "https://avatars.githubusercontent.com/u/1"},
        }
    ])
    mock_gh.get_commit_detail = AsyncMock(return_value={
        "sha": "sha_commit_1",
        "files": [
            {"filename": "src/app.py", "status": "added", "additions": 30, "deletions": 0, "patch": "@@ +1,30 @@"}
        ]
    })
    mock_gh.get_issues = AsyncMock(return_value=[
        {
            "number": 101,
            "title": "Bug in query sorting",
            "body": "Sorting does not respect order",
            "state": "open",
            "labels": [{"name": "bug"}],
            "created_at": "2026-09-21T08:00:00Z",
            "comments": 1,
        }
    ])
    mock_gh.get_issue_comments = AsyncMock(return_value=[
        {"user": {"login": "bob_maintainer"}, "body": "Looking into this"}
    ])
    mock_gh.get_pull_requests = AsyncMock(return_value=[
        {
            "number": 202,
            "title": "Fix query sorting bug",
            "body": "Resolves issue #101",
            "state": "closed",
            "merged_at": "2026-09-21T09:00:00Z",
            "created_at": "2026-09-21T08:30:00Z",
            "user": {"login": "alice_dev", "avatar_url": "https://avatars.githubusercontent.com/u/1"},
        }
    ])
    mock_gh.get_pull_request_files = AsyncMock(return_value=[
        {"filename": "src/app.py", "status": "modified", "additions": 5, "deletions": 1, "patch": "@@ -1 +1 @@"}
    ])
    mock_gh.get_pull_request_reviews = AsyncMock(return_value=[
        {"user": {"login": "bob_maintainer"}, "state": "APPROVED", "body": "LGTM!"}
    ])

    pipeline = IngestionPipeline(db=session, client=mock_gh)
    await pipeline.run(repo.id, job.id)

    # Assertions on stored entities
    session.refresh(repo)
    session.refresh(job)

    assert repo.status == RepositoryStatus.READY
    assert repo.description == "Mocked test repository"
    assert job.status == JobStatus.COMPLETED
    assert job.progress_pct == 100
    assert "Repository ready" in job.current_step

    # Assert Files
    files = session.query(File).filter_by(repository_id=repo.id).all()
    assert len(files) == 2
    paths = {f.path for f in files}
    assert "src/app.py" in paths
    assert "README.md" in paths

    # Assert Commits & Contributors
    commits = session.query(Commit).filter_by(repository_id=repo.id).all()
    assert len(commits) == 1
    assert commits[0].sha == "sha_commit_1"

    contributors = session.query(Contributor).all()
    assert len(contributors) >= 1
    assert any(c.username == "alice_dev" for c in contributors)

    # Assert Issues
    issues = session.query(Issue).filter_by(repository_id=repo.id).all()
    assert len(issues) == 1
    assert issues[0].number == 101

    # Assert Pull Requests
    prs = session.query(PullRequest).filter_by(repository_id=repo.id).all()
    assert len(prs) == 1
    assert prs[0].number == 202
    assert prs[0].is_merged is True

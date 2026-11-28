import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app

# In-memory SQLite async engine for hermetic test execution
TEST_DB_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(
    TEST_DB_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = async_sessionmaker(
    bind=test_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


@pytest.fixture(scope="function", autouse=True)
async def setup_test_db():
    # Vector type and postgres-specific constructs in SQLite: create minimal tables for endpoint tests
    async with test_engine.begin() as conn:
        # SQLite doesn't have vector extension; create core test tables directly
        await conn.execute(text("""
            CREATE TABLE repositories (
                id TEXT PRIMARY KEY,
                url TEXT UNIQUE NOT NULL,
                owner TEXT NOT NULL,
                name TEXT NOT NULL,
                default_branch TEXT DEFAULT 'main',
                description TEXT,
                status TEXT NOT NULL,
                last_indexed_at TIMESTAMP,
                created_at TIMESTAMP NOT NULL,
                updated_at TIMESTAMP NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE repository_analysis_jobs (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                job_type TEXT NOT NULL,
                status TEXT NOT NULL,
                progress_pct INTEGER DEFAULT 0,
                current_step TEXT,
                error_message TEXT,
                started_at TIMESTAMP,
                completed_at TIMESTAMP,
                created_at TIMESTAMP NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE files (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                path TEXT NOT NULL,
                language TEXT,
                size_bytes INTEGER DEFAULT 0,
                last_commit_sha TEXT,
                created_at TIMESTAMP NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE symbols (
                id TEXT PRIMARY KEY,
                file_id TEXT NOT NULL,
                name TEXT NOT NULL,
                symbol_type TEXT NOT NULL,
                signature TEXT,
                start_line INTEGER NOT NULL,
                end_line INTEGER NOT NULL,
                docstring TEXT,
                code_content TEXT
            );
        """))
        await conn.execute(text("""
            CREATE TABLE commits (
                sha TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                contributor_id TEXT,
                author_name TEXT NOT NULL,
                author_email TEXT NOT NULL,
                committed_at TIMESTAMP NOT NULL,
                message TEXT NOT NULL,
                pull_request_id TEXT
            );
        """))
        await conn.execute(text("""
            CREATE TABLE issues (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                number INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT,
                state TEXT DEFAULT 'open',
                author_id TEXT,
                labels TEXT,
                created_at TIMESTAMP NOT NULL,
                closed_at TIMESTAMP
            );
        """))
        await conn.execute(text("""
            CREATE TABLE pull_requests (
                id TEXT PRIMARY KEY,
                repository_id TEXT NOT NULL,
                number INTEGER NOT NULL,
                title TEXT NOT NULL,
                body TEXT,
                state TEXT DEFAULT 'open',
                author_id TEXT,
                is_merged BOOLEAN DEFAULT 0,
                merged_at TIMESTAMP,
                created_at TIMESTAMP NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE pull_request_reviews (
                id TEXT PRIMARY KEY,
                pull_request_id TEXT NOT NULL,
                reviewer_name TEXT NOT NULL,
                state TEXT DEFAULT 'COMMENTED',
                body TEXT,
                submitted_at TIMESTAMP NOT NULL
            );
        """))
        await conn.execute(text("""
            CREATE TABLE pull_request_files (
                id TEXT PRIMARY KEY,
                pull_request_id TEXT NOT NULL,
                filename TEXT NOT NULL,
                status TEXT DEFAULT 'modified',
                additions INTEGER DEFAULT 0,
                deletions INTEGER DEFAULT 0,
                patch TEXT
            );
        """))
    yield
    async with test_engine.begin() as conn:
        await conn.execute(text("DROP TABLE IF EXISTS pull_request_files;"))
        await conn.execute(text("DROP TABLE IF EXISTS pull_request_reviews;"))
        await conn.execute(text("DROP TABLE IF EXISTS pull_requests;"))
        await conn.execute(text("DROP TABLE IF EXISTS issues;"))
        await conn.execute(text("DROP TABLE IF EXISTS commits;"))
        await conn.execute(text("DROP TABLE IF EXISTS symbols;"))
        await conn.execute(text("DROP TABLE IF EXISTS files;"))
        await conn.execute(text("DROP TABLE IF EXISTS repository_analysis_jobs;"))
        await conn.execute(text("DROP TABLE IF EXISTS repositories;"))


async def override_get_db():
    async with TestingSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest.mark.asyncio
async def test_create_repository_validation():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Invalid GitHub URL
        resp_invalid = await client.post("/api/repositories", json={"url": "https://notgithub.com/foo/bar"})
        assert resp_invalid.status_code == 422

        # Valid GitHub URL
        resp_valid = await client.post("/api/repositories", json={"url": "https://github.com/torvalds/linux"})
        assert resp_valid.status_code == 201
        data = resp_valid.json()
        assert data["owner"] == "torvalds"
        assert data["name"] == "linux"
        assert data["status"] == "QUEUED"
        repo_id = data["id"]

        # Duplicate URL returns existing
        resp_dup = await client.post("/api/repositories", json={"url": "https://github.com/torvalds/linux"})
        assert resp_dup.status_code == 201
        assert resp_dup.json()["id"] == repo_id


@pytest.mark.asyncio
async def test_get_repository_and_status():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        # Create repo
        create_resp = await client.post("/api/repositories", json={"url": "https://github.com/psf/requests"})
        repo_id = create_resp.json()["id"]

        # Get repo by ID
        get_resp = await client.get(f"/api/repositories/{repo_id}")
        assert get_resp.status_code == 200
        assert get_resp.json()["name"] == "requests"

        # Get repo status
        status_resp = await client.get(f"/api/repositories/{repo_id}/status")
        assert status_resp.status_code == 200
        status_data = status_resp.json()
        assert status_data["repository_id"] == repo_id
        assert "status" in status_data
        assert "active_job" in status_data
        assert status_data["active_job"]["status"] == "QUEUED"


@pytest.mark.asyncio
async def test_paginated_endpoints():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        create_resp = await client.post("/api/repositories", json={"url": "https://github.com/fastapi/fastapi"})
        repo_id = create_resp.json()["id"]

        # Files pagination
        files_resp = await client.get(f"/api/repositories/{repo_id}/files?page=1&page_size=10")
        assert files_resp.status_code == 200
        assert files_resp.json()["total"] == 0
        assert files_resp.json()["items"] == []

        # Commits pagination
        commits_resp = await client.get(f"/api/repositories/{repo_id}/commits?page=1&page_size=10")
        assert commits_resp.status_code == 200
        assert commits_resp.json()["total"] == 0

        # Issues pagination
        issues_resp = await client.get(f"/api/repositories/{repo_id}/issues?page=1&page_size=10")
        assert issues_resp.status_code == 200
        assert issues_resp.json()["total"] == 0

        # Pulls pagination
        pulls_resp = await client.get(f"/api/repositories/{repo_id}/pulls?page=1&page_size=10")
        assert pulls_resp.status_code == 200
        assert pulls_resp.json()["total"] == 0


@pytest.mark.asyncio
async def test_get_pull_request_diff():
    import uuid
    from datetime import datetime, timezone
    from app.models.all_models import PullRequest, PullRequestFile

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        create_resp = await client.post("/api/repositories", json={"url": "https://github.com/test-org/diff-repo"})
        repo_id = uuid.UUID(create_resp.json()["id"])

        # Insert a PR and PR files directly into test DB via ORM
        pr_id = uuid.uuid4()
        now = datetime.now(timezone.utc)

        async with TestingSessionLocal() as session:
            pr = PullRequest(
                id=pr_id,
                repository_id=repo_id,
                number=457,
                title="Test PR title",
                body="Description of PR",
                state="closed",
                is_merged=True,
                created_at=now,
            )
            session.add(pr)
            file_record = PullRequestFile(
                id=uuid.uuid4(),
                pull_request_id=pr_id,
                filename="Jenkinsfile",
                status="modified",
                additions=13,
                deletions=154,
                patch="@@ -1,5 +1,6 @@\n+test line",
            )
            session.add(file_record)
            await session.commit()

        # Fetch PR diff
        diff_resp = await client.get(f"/api/repositories/{repo_id}/pulls/457")
        assert diff_resp.status_code == 200
        data = diff_resp.json()
        assert data["number"] == 457
        assert data["title"] == "Test PR title"
        assert len(data["files"]) == 1
        assert data["files"][0]["filename"] == "Jenkinsfile"
        assert data["files"][0]["additions"] == 13
        assert data["files"][0]["deletions"] == 154
        assert "+test line" in data["files"][0]["patch"]

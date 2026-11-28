import datetime
import hashlib
import hmac
import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.api.webhooks import verify_github_signature
from app.core.config import settings
from app.db.session import get_db, get_sync_db
from app.main import app
from app.models.all_models import (
    Base,
    Commit,
    File,
    Issue,
    PullRequest,
    Relationship,
    RelationshipType,
    Repository,
)


@pytest.fixture
def webhook_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def sample_repo(webhook_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/facebook/react",
        owner="facebook",
        name="react",
        default_branch="main",
    )
    webhook_db.add(repo)
    webhook_db.commit()
    return repo


def test_hmac_signature_verification():
    secret = "secret-token-12345"
    body = b'{"action": "ping"}'
    valid_sig = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    assert verify_github_signature(body, valid_sig, secret) is True
    assert verify_github_signature(body, "sha256=invalidhash", secret) is False
    assert verify_github_signature(body, None, secret) is False
    assert verify_github_signature(body, None, None) is True


@pytest.mark.asyncio
async def test_webhook_ping_event(webhook_db: Session):
    app.dependency_overrides[get_db] = lambda: webhook_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            f"{settings.API_V1_STR}/webhooks/github",
            headers={"X-GitHub-Event": "ping"},
            json={"zen": "Design for failure.", "hook_id": 12345},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "pong"
        assert data["zen"] == "Design for failure."
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_webhook_push_event(webhook_db: Session, sample_repo: Repository):
    app.dependency_overrides[get_sync_db] = lambda: webhook_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "repository": {
                "full_name": "facebook/react",
                "html_url": "https://github.com/facebook/react",
                "name": "react",
                "owner": {"login": "facebook"},
            },
            "commits": [
                {
                    "id": "c1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0",
                    "message": "fix: update fiber reconciliation workloop",
                    "author": {"name": "Test Contributor", "email": "contributor@test.com"},
                    "modified": ["packages/react-reconciler/src/ReactFiberWorkLoop.js"],
                    "added": [],
                }
            ],
        }

        response = await client.post(
            f"{settings.API_V1_STR}/webhooks/github",
            headers={"X-GitHub-Event": "push"},
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["event"] == "push"
        assert data["result"]["commits_processed"] == 1

        # Check DB was incrementally updated
        commit = webhook_db.query(Commit).filter(Commit.sha == "c1a2b3c4d5e6f7a8b9c0d1e2f3a4b5c6d7e8f9a0").first()
        assert commit is not None
        assert "fiber" in commit.message

        file_rec = webhook_db.query(File).filter(File.path == "packages/react-reconciler/src/ReactFiberWorkLoop.js").first()
        assert file_rec is not None
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_webhook_pull_request_event(webhook_db: Session, sample_repo: Repository):
    # Pre-create issue #42 to test auto issue-linking
    issue = Issue(
        id=uuid.uuid4(),
        repository_id=sample_repo.id,
        number=42,
        title="Fiber out of order race",
        body="Race condition when rendering deeply nested roots.",
        state="open",
        created_at=datetime.datetime.now(datetime.UTC),
    )
    webhook_db.add(issue)
    webhook_db.commit()

    app.dependency_overrides[get_sync_db] = lambda: webhook_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        payload = {
            "action": "opened",
            "repository": {"full_name": "facebook/react", "name": "react", "owner": {"login": "facebook"}},
            "pull_request": {
                "number": 105,
                "title": "fix: resolve fiber race condition (Fixes #42)",
                "body": "This patch prevents disordered queue processing. Fixes #42.",
                "merged": False,
            },
        }

        response = await client.post(
            f"{settings.API_V1_STR}/webhooks/github",
            headers={"X-GitHub-Event": "pull_request"},
            json=payload,
        )
        assert response.status_code == 200
        data = response.json()
        assert data["result"]["pr_number"] == 105

        pr = webhook_db.query(PullRequest).filter(PullRequest.number == 105).first()
        assert pr is not None
        assert pr.state == "open"

        # Verify FIXES relationship was generated
        rel = (
            webhook_db.query(Relationship)
            .filter(
                Relationship.source_id == str(pr.id),
                Relationship.target_id == str(issue.id),
                Relationship.relationship_type == RelationshipType.FIXES,
            )
            .first()
        )
        assert rel is not None
    app.dependency_overrides.clear()


@pytest.mark.asyncio
async def test_webhook_unregistered_repo_acknowledgement(webhook_db: Session):
    app.dependency_overrides[get_db] = lambda: webhook_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        response = await client.post(
            f"{settings.API_V1_STR}/webhooks/github",
            headers={"X-GitHub-Event": "push"},
            json={"repository": {"full_name": "unknown/untracked-project", "name": "untracked-project"}},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "acknowledged"
        assert "not currently tracked" in data["reason"]
    app.dependency_overrides.clear()

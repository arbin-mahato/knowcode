import uuid

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.db.session import get_db
from app.main import app
from app.models.all_models import (
    Base,
    File,
    Repository,
    Symbol,
)


@pytest.fixture
def api_test_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.mark.asyncio
async def test_agent_investigate_endpoint_and_validation(api_test_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/fastapi/fastapi",
        owner="fastapi",
        name="fastapi",
        default_branch="main",
    )
    api_test_db.add(repo)
    api_test_db.flush()

    f = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="fastapi/routing.py",
        language="python",
    )
    api_test_db.add(f)
    api_test_db.flush()

    s = Symbol(
        id=uuid.uuid4(),
        file_id=f.id,
        name="get_request_handler",
        symbol_type="function",
        start_line=10,
        end_line=25,
        signature="def get_request_handler()",
        docstring="Return request handler callable.",
        code_content="def get_request_handler():\n    return lambda r: None\n",
    )
    api_test_db.add(s)
    api_test_db.commit()

    # Create an async wrapper around the sqlite sync session
    from unittest.mock import AsyncMock

    async def override_get_db():
        mock_async_session = AsyncMock()
        mock_async_session.scalar.side_effect = lambda q: api_test_db.scalar(q)
        mock_async_session.run_sync.side_effect = lambda fn: fn(api_test_db)
        yield mock_async_session

    prev_override = app.dependency_overrides.get(get_db)
    app.dependency_overrides[get_db] = override_get_db

    try:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as ac:
            # 1. Test 404 for unknown repository
            bad_id = str(uuid.uuid4())
            resp_404 = await ac.post(
                "/api/agent/investigate",
                json={"repository_id": bad_id, "question": "Why does this exist?"},
            )
            assert resp_404.status_code == 404

            # 2. Test valid repository investigation
            resp = await ac.post(
                "/api/agent/investigate",
                json={
                    "repository_id": str(repo.id),
                    "question": "Why does get_request_handler() exist?",
                    "context": {"symbol_name": "get_request_handler"},
                },
            )
            assert resp.status_code == 200
            data = resp.json()
            assert data["repository_id"] == str(repo.id)
            assert len(data["trace"]) >= 9
            assert "what_it_does" in data["sections"]
            assert "evidence" in data["sections"]
            assert len(data["evidence"]["symbols"]) >= 1
    finally:
        if prev_override:
            app.dependency_overrides[get_db] = prev_override
        else:
            app.dependency_overrides.pop(get_db, None)

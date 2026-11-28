from unittest.mock import AsyncMock, MagicMock, patch

import pytest

from app.services.github.client import GitHubClient
from app.services.github.exceptions import (
    GitHubNotFoundError,
    parse_github_url,
    parse_next_link,
)


def test_parse_github_url_valid_and_invalid():
    # Valid formats
    owner, repo = parse_github_url("https://github.com/facebook/react")
    assert owner == "facebook" and repo == "react"

    owner, repo = parse_github_url("https://github.com/torvalds/linux.git")
    assert owner == "torvalds" and repo == "linux"

    owner, repo = parse_github_url("http://github.com/fastapi/fastapi/")
    assert owner == "fastapi" and repo == "fastapi"

    # Invalid formats
    with pytest.raises(ValueError):
        parse_github_url("https://gitlab.com/owner/repo")

    with pytest.raises(ValueError):
        parse_github_url("https://github.com/onlyonepart")


def test_parse_next_link_header():
    header = (
        '<https://api.github.com/repositories/1/commits?page=2>; rel="next", '
        '<https://api.github.com/repositories/1/commits?page=10>; rel="last"'
    )
    next_url = parse_next_link(header)
    assert next_url == "https://api.github.com/repositories/1/commits?page=2"

    assert parse_next_link(None) is None
    assert parse_next_link('<https://api.github.com/repositories/1/commits?page=1>; rel="prev"') is None


@pytest.mark.asyncio
async def test_github_client_authentication_header():
    client = GitHubClient(token="ghp_test_token_12345")
    headers = client._get_headers()
    assert headers["Authorization"] == "Bearer ghp_test_token_12345"
    assert "User-Agent" in headers


@pytest.mark.asyncio
async def test_github_client_rate_limit_retry():
    client = GitHubClient(token=None, max_retries=1, base_delay=0.01)

    mock_resp_429 = MagicMock()
    mock_resp_429.status_code = 429
    mock_resp_429.text = "rate limit exceeded"
    mock_resp_429.headers = {"Retry-After": "1"}

    mock_resp_200 = MagicMock()
    mock_resp_200.status_code = 200
    mock_resp_200.json.return_value = {"id": 123, "name": "react"}

    with patch("httpx.AsyncClient.request", new_callable=AsyncMock) as mock_request:
        # First attempt returns 429, retry returns 200
        mock_request.side_effect = [mock_resp_429, mock_resp_200]
        data = await client.get("/repos/facebook/react")
        assert data["name"] == "react"
        assert mock_request.call_count == 2


@pytest.mark.asyncio
async def test_github_client_not_found_error():
    client = GitHubClient(token=None, max_retries=0)

    mock_resp_404 = MagicMock()
    mock_resp_404.status_code = 404
    mock_resp_404.text = "Not Found"

    with patch("httpx.AsyncClient.request", new_callable=AsyncMock) as mock_request:
        mock_request.return_value = mock_resp_404
        with pytest.raises(GitHubNotFoundError):
            await client.get("/repos/nonexistent/project")


@pytest.mark.asyncio
async def test_github_client_pagination():
    client = GitHubClient(token=None, max_retries=0)

    # Page 1 response
    page1_resp = MagicMock()
    page1_resp.status_code = 200
    page1_resp.json.return_value = [{"sha": "c1"}, {"sha": "c2"}]
    page1_resp.headers = {"Link": '<https://api.github.com/repos/owner/repo/commits?page=2>; rel="next"'}

    # Page 2 response
    page2_resp = MagicMock()
    page2_resp.status_code = 200
    page2_resp.json.return_value = [{"sha": "c3"}]
    page2_resp.headers = {}

    with patch("httpx.AsyncClient.request", new_callable=AsyncMock) as mock_request:
        mock_request.side_effect = [page1_resp, page2_resp]

        results = []
        async for item in client.paginate("/repos/owner/repo/commits", max_items=10):
            results.append(item)

        assert len(results) == 3
        assert results[0]["sha"] == "c1"
        assert results[2]["sha"] == "c3"

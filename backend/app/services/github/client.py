import asyncio
import logging
from collections.abc import AsyncGenerator
from typing import Any

import httpx

from app.core.config import settings
from app.services.github.exceptions import (
    GitHubAPIError,
    GitHubAuthenticationError,
    GitHubNotFoundError,
    GitHubRateLimitError,
    parse_next_link,
)

logger = logging.getLogger(__name__)


class GitHubClient:
    """
    Robust asynchronous GitHub REST API client with:
    - Automatic Authorization header (via GITHUB_TOKEN)
    - Full Link header pagination
    - Exponential backoff retry on 429 and 403 secondary rate limits
    - Timeouts and connection resilience
    """

    BASE_URL = "https://api.github.com"

    def __init__(
        self,
        token: str | None = None,
        max_retries: int = 3,
        base_delay: float = 1.0,
        timeout: float = 30.0,
    ):
        if token:
            self.token = token
        elif settings.GITHUB_TOKEN:
            self.token = settings.GITHUB_TOKEN
        else:
            self.token = self._auto_detect_token()
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.timeout = timeout

    @staticmethod
    def _auto_detect_token() -> str | None:
        import os
        import subprocess
        env_tok = os.environ.get("GITHUB_TOKEN")
        if env_tok:
            return env_tok
        try:
            res = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True, timeout=2)
            if res.returncode == 0 and res.stdout.strip():
                return res.stdout.strip()
        except Exception:
            pass
        return None

    def _get_headers(self) -> dict[str, str]:
        headers = {
            "Accept": "application/vnd.github.v3+json",
            "User-Agent": "KnowCode-Intelligence-Platform",
        }
        if self.token:
            headers["Authorization"] = f"Bearer {self.token}"
        return headers

    async def _request(
        self,
        method: str,
        endpoint_or_url: str,
        params: dict[str, Any] | None = None,
        retries: int = 0,
    ) -> httpx.Response:
        url = (
            endpoint_or_url
            if endpoint_or_url.startswith("http")
            else f"{self.BASE_URL}/{endpoint_or_url.lstrip('/')}"
        )
        headers = self._get_headers()

        async with httpx.AsyncClient(timeout=self.timeout) as client:
            try:
                response = await client.request(method, url, headers=headers, params=params)

                # Check for rate limiting
                if response.status_code in (429, 403):
                    msg = response.text.lower()
                    is_rate_limit = (
                        response.status_code == 429
                        or "rate limit" in msg
                        or "secondary rate limit" in msg
                    )

                    if is_rate_limit:
                        retry_after_str = response.headers.get("Retry-After")
                        retry_after = int(retry_after_str) if retry_after_str and retry_after_str.isdigit() else None

                        if retries < self.max_retries:
                            delay = retry_after if retry_after else (self.base_delay * (2 ** retries))
                            logger.warning(
                                f"GitHub rate limit hit for {url}. Backing off for {delay}s (retry {retries + 1}/{self.max_retries})"
                            )
                            await asyncio.sleep(delay)
                            return await self._request(method, endpoint_or_url, params, retries=retries + 1)
                        raise GitHubRateLimitError(
                            f"GitHub API rate limit exceeded: {response.text}",
                            status_code=response.status_code,
                            retry_after=retry_after,
                        )

                if response.status_code == 401:
                    raise GitHubAuthenticationError(
                        "GitHub Authentication failed. Verify your GITHUB_TOKEN.",
                        status_code=401,
                    )
                if response.status_code == 404:
                    raise GitHubNotFoundError(
                        f"Resource not found on GitHub: {url}",
                        status_code=404,
                    )
                if response.status_code >= 400:
                    raise GitHubAPIError(
                        f"GitHub API Error {response.status_code}: {response.text}",
                        status_code=response.status_code,
                    )

                return response

            except httpx.RequestError as exc:
                if retries < self.max_retries:
                    delay = self.base_delay * (2 ** retries)
                    logger.warning(f"Network error {exc} on {url}. Retrying in {delay}s...")
                    await asyncio.sleep(delay)
                    return await self._request(method, endpoint_or_url, params, retries=retries + 1)
                raise GitHubAPIError(f"Network failure communicating with GitHub: {exc}")

    async def get(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        resp = await self._request("GET", endpoint, params=params)
        return resp.json()

    async def paginate(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        max_items: int = 500,
    ) -> AsyncGenerator[dict[str, Any], None]:
        """
        Iterates through paginated GitHub results using Link headers.
        Yields each individual record up to max_items.
        """
        next_url: str | None = endpoint
        request_params = dict(params or {})
        request_params.setdefault("per_page", 100)
        items_yielded = 0

        while next_url and items_yielded < max_items:
            resp = await self._request("GET", next_url, params=request_params if next_url == endpoint else None)
            data = resp.json()

            if isinstance(data, list):
                for item in data:
                    yield item
                    items_yielded += 1
                    if items_yielded >= max_items:
                        break
            elif isinstance(data, dict) and "items" in data:  # search endpoints
                for item in data["items"]:
                    yield item
                    items_yielded += 1
                    if items_yielded >= max_items:
                        break
            else:
                break

            link_header = resp.headers.get("Link")
            next_url = parse_next_link(link_header)

    # ==========================================================================
    # DOMAIN SPECIFIC GITHUB ENDPOINTS
    # ==========================================================================

    async def get_repository_metadata(self, owner: str, repo: str) -> dict[str, Any]:
        """Fetch repository details: owner, name, description, default branch, etc."""
        return await self.get(f"/repos/{owner}/{repo}")

    async def get_branches(self, owner: str, repo: str) -> list[dict[str, Any]]:
        """Fetch branches for the repository."""
        branches = []
        async for branch in self.paginate(f"/repos/{owner}/{repo}/branches", max_items=50):
            branches.append(branch)
        return branches

    async def get_tree(self, owner: str, repo: str, tree_sha: str = "HEAD", recursive: bool = True) -> list[dict[str, Any]]:
        """
        Fetches full repository file tree in a single network request.
        """
        params = {"recursive": "1"} if recursive else {}
        data = await self.get(f"/repos/{owner}/{repo}/git/trees/{tree_sha}", params=params)
        return data.get("tree", [])

    async def get_commits(self, owner: str, repo: str, limit: int = 100) -> list[dict[str, Any]]:
        """Fetch commit history."""
        commits = []
        async for commit in self.paginate(f"/repos/{owner}/{repo}/commits", max_items=limit):
            commits.append(commit)
        return commits

    async def get_commit_detail(self, owner: str, repo: str, sha: str) -> dict[str, Any]:
        """Fetch detailed commit with files, diff patches, additions, and deletions."""
        return await self.get(f"/repos/{owner}/{repo}/commits/{sha}")

    async def get_issues(self, owner: str, repo: str, state: str = "all", limit: int = 500) -> list[dict[str, Any]]:
        """Fetch issues (filtering out pull requests which GitHub includes in /issues)."""
        issues = []
        async for item in self.paginate(f"/repos/{owner}/{repo}/issues", params={"state": state}, max_items=limit):
            # GitHub returns PRs in /issues endpoint with a 'pull_request' key
            if "pull_request" not in item:
                issues.append(item)
        return issues

    async def get_issue_comments(self, owner: str, repo: str, issue_number: int, limit: int = 50) -> list[dict[str, Any]]:
        """Fetch comments for a specific issue."""
        comments = []
        async for c in self.paginate(f"/repos/{owner}/{repo}/issues/{issue_number}/comments", max_items=limit):
            comments.append(c)
        return comments

    async def get_pull_requests(self, owner: str, repo: str, state: str = "all", limit: int = 500) -> list[dict[str, Any]]:
        """Fetch pull requests."""
        prs = []
        async for pr in self.paginate(f"/repos/{owner}/{repo}/pulls", params={"state": state}, max_items=limit):
            prs.append(pr)
        return prs

    async def get_pull_request_files(self, owner: str, repo: str, pull_number: int) -> list[dict[str, Any]]:
        """Fetch list of changed files, patches, and stats in a PR."""
        files = []
        async for f in self.paginate(f"/repos/{owner}/{repo}/pulls/{pull_number}/files", max_items=100):
            files.append(f)
        return files

    async def get_pull_request_reviews(self, owner: str, repo: str, pull_number: int) -> list[dict[str, Any]]:
        """Fetch reviews submitted on a PR."""
        reviews = []
        async for r in self.paginate(f"/repos/{owner}/{repo}/pulls/{pull_number}/reviews", max_items=50):
            reviews.append(r)
        return reviews

    async def get_review_comments(self, owner: str, repo: str, pull_number: int) -> list[dict[str, Any]]:
        """Fetch review comments anchored to diff lines."""
        comments = []
        async for c in self.paginate(f"/repos/{owner}/{repo}/pulls/{pull_number}/comments", max_items=100):
            comments.append(c)
        return comments

    async def get_contributors(self, owner: str, repo: str, limit: int = 100) -> list[dict[str, Any]]:
        """Fetch repository contributors."""
        contributors = []
        async for contributor in self.paginate(f"/repos/{owner}/{repo}/contributors", max_items=limit):
            contributors.append(contributor)
        return contributors

    async def get_file_content(self, owner: str, repo: str, path: str, ref: str = "HEAD") -> str | None:
        """Fetches decoded raw text of a repository file."""
        try:
            url = f"/repos/{owner}/{repo}/contents/{path}"
            resp = await self._request("GET", url, params={"ref": ref})
            data = resp.json()
            if isinstance(data, dict) and "content" in data:
                import base64
                raw_b64 = data["content"].replace("\n", "").strip()
                return base64.b64decode(raw_b64).decode("utf-8", errors="replace")
        except Exception as e:
            logger.debug(f"Could not fetch file content for {path}: {e}")
        return None

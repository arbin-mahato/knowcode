import re


class GitHubAPIError(Exception):
    """Base exception for GitHub API errors."""

    def __init__(self, message: str, status_code: int = 500, retry_after: int | None = None):
        super().__init__(message)
        self.message = message
        self.status_code = status_code
        self.retry_after = retry_after


class GitHubRateLimitError(GitHubAPIError):
    """Raised when GitHub API rate limit is reached (403 or 429)."""
    pass


class GitHubNotFoundError(GitHubAPIError):
    """Raised when repository or resource is not found (404)."""
    pass


class GitHubAuthenticationError(GitHubAPIError):
    """Raised on invalid token or unauthorized access (401)."""
    pass


def parse_github_url(url: str) -> tuple[str, str]:
    """
    Extracts owner and repo from a GitHub URL.
    Supports formats:
      - https://github.com/owner/repo
      - https://github.com/owner/repo.git
      - http://github.com/owner/repo/
    """
    clean_url = url.strip().rstrip("/")
    match = re.match(r"^https?://(?:www\.)?github\.com/([^/]+)/([^/]+)$", clean_url)
    if not match:
        raise ValueError("Invalid GitHub URL format. Expected https://github.com/owner/repo")
    owner, repo = match.groups()
    if repo.endswith(".git"):
        repo = repo[:-4]
    return owner, repo


def parse_next_link(link_header: str | None) -> str | None:
    """Extract next URL from GitHub Link header."""
    if not link_header:
        return None
    links = link_header.split(",")
    for link in links:
        parts = link.split(";")
        if len(parts) >= 2 and 'rel="next"' in parts[1]:
            return parts[0].strip().strip("<>")
    return None

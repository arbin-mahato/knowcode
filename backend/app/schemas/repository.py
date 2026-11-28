import re
from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, Field, field_validator

from app.models.all_models import JobStatus, JobType, RepositoryStatus


class RepositoryBase(BaseModel):
    url: str = Field(..., description="GitHub repository URL, e.g. https://github.com/owner/repo")

    @field_validator("url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        pattern = r"^https?://(www\.)?github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$"
        if not re.match(pattern, v):
            raise ValueError("Invalid GitHub repository URL. Must be in the format https://github.com/owner/repo")
        return v


class RepositoryCreate(RepositoryBase):
    pass


class JobSummary(BaseModel):
    id: UUID
    job_type: JobType
    status: JobStatus
    progress_pct: int
    current_step: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    error_message: str | None = None

    model_config = {"from_attributes": True}


class RepositoryRead(BaseModel):
    id: UUID
    url: str
    owner: str
    name: str
    default_branch: str
    description: str | None = None
    status: RepositoryStatus
    last_indexed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RepositoryStatusRead(BaseModel):
    repository_id: UUID
    status: RepositoryStatus
    last_indexed_at: datetime | None = None
    active_job: JobSummary | None = None
    files_count: int = 0
    symbols_count: int = 0
    commits_count: int = 0
    issues_count: int = 0
    open_issues_count: int = 0
    closed_issues_count: int = 0
    pull_requests_count: int = 0
    open_pull_requests_count: int = 0
    merged_pull_requests_count: int = 0
    reviews_count: int = 0
    contributors_count: int = 0
    rate_limit_warning: str | None = None

    model_config = {"from_attributes": True}


class FileRead(BaseModel):
    id: UUID
    repository_id: UUID
    path: str
    language: str | None = None
    size_bytes: int
    last_commit_sha: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class CommitRead(BaseModel):
    sha: str
    repository_id: UUID
    author_name: str
    author_email: str
    committed_at: datetime
    message: str
    pull_request_id: UUID | None = None

    model_config = {"from_attributes": True}


class IssueRead(BaseModel):
    id: UUID
    repository_id: UUID
    number: int
    title: str
    body: str | None = None
    state: str
    labels: list[dict | str] | None = None
    created_at: datetime
    closed_at: datetime | None = None

    model_config = {"from_attributes": True}


class PullRequestRead(BaseModel):
    id: UUID
    repository_id: UUID
    number: int
    title: str
    body: str | None = None
    state: str
    is_merged: bool
    author_name: str | None = None
    merged_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class SymbolRead(BaseModel):
    id: UUID
    file_id: UUID
    name: str
    symbol_type: str
    signature: str | None = None
    start_line: int
    end_line: int
    docstring: str | None = None
    code_content: str | None = None
    file_path: str | None = None

    model_config = {"from_attributes": True}


class PaginatedResponse(BaseModel):
    items: list
    total: int
    page: int
    page_size: int
    has_next: bool

import enum
import uuid
from datetime import datetime
from typing import Optional

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base

# ==============================================================================
# ENUMS
# ==============================================================================

class RepositoryStatus(enum.StrEnum):
    NOT_INDEXED = "NOT_INDEXED"
    QUEUED = "QUEUED"
    INDEXING = "INDEXING"
    READY = "READY"
    FAILED = "FAILED"
    UPDATING = "UPDATING"


class JobStatus(enum.StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


class JobType(enum.StrEnum):
    INGESTION = "ingestion"
    INDEXING = "indexing"
    EMBEDDING_GENERATION = "embedding_generation"
    INCREMENTAL_UPDATE = "incremental_update"


class RelationshipType(enum.StrEnum):
    DEFINES = "DEFINES"
    INTRODUCED_BY = "INTRODUCED_BY"
    MODIFIED_BY = "MODIFIED_BY"
    FIXES = "FIXES"
    REFERENCES = "REFERENCES"
    TOUCHES = "TOUCHES"
    REVIEWED_IN = "REVIEWED_IN"
    RELATED_TO = "RELATED_TO"
    DEPENDS_ON = "DEPENDS_ON"
    TESTED_BY = "TESTED_BY"
    SIMILAR_TO = "SIMILAR_TO"
    CALLS = "CALLS"
    IMPORTS_FROM = "IMPORTS_FROM"
    CONTAINS = "CONTAINS"


# ==============================================================================
# CORE MODELS
# ==============================================================================

class Repository(Base):
    __tablename__ = "repositories"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    url: Mapped[str] = mapped_column(String(512), unique=True, index=True, nullable=False)
    owner: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    default_branch: Mapped[str] = mapped_column(String(100), default="main")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[RepositoryStatus] = mapped_column(
        Enum(RepositoryStatus, native_enum=False, length=50), default=RepositoryStatus.NOT_INDEXED, nullable=False, index=True
    )
    last_indexed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    # Relationships
    branches: Mapped[list["Branch"]] = relationship("Branch", back_populates="repository", cascade="all, delete-orphan")
    files: Mapped[list["File"]] = relationship("File", back_populates="repository", cascade="all, delete-orphan")
    commits: Mapped[list["Commit"]] = relationship("Commit", back_populates="repository", cascade="all, delete-orphan")
    issues: Mapped[list["Issue"]] = relationship("Issue", back_populates="repository", cascade="all, delete-orphan")
    pull_requests: Mapped[list["PullRequest"]] = relationship("PullRequest", back_populates="repository", cascade="all, delete-orphan")
    analysis_jobs: Mapped[list["RepositoryAnalysisJob"]] = relationship("RepositoryAnalysisJob", back_populates="repository", cascade="all, delete-orphan")
    embeddings: Mapped[list["Embedding"]] = relationship("Embedding", back_populates="repository", cascade="all, delete-orphan")
    insights: Mapped[list["Insight"]] = relationship("Insight", back_populates="repository", cascade="all, delete-orphan")
    recommendations: Mapped[list["Recommendation"]] = relationship("Recommendation", back_populates="repository", cascade="all, delete-orphan")


class Branch(Base):
    __tablename__ = "branches"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_default: Mapped[bool] = mapped_column(Boolean, default=False)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="branches")


class File(Base):
    __tablename__ = "files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    path: Mapped[str] = mapped_column(String(1024), index=True, nullable=False)
    language: Mapped[str | None] = mapped_column(String(100), index=True, nullable=True)
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    last_commit_sha: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="files")
    symbols: Mapped[list["Symbol"]] = relationship("Symbol", back_populates="file", cascade="all, delete-orphan")
    commit_files: Mapped[list["CommitFile"]] = relationship("CommitFile", back_populates="file")


class Symbol(Base):
    __tablename__ = "symbols"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    file_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("files.id", ondelete="CASCADE"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    symbol_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # function, class, method
    signature: Mapped[str | None] = mapped_column(Text, nullable=True)
    start_line: Mapped[int] = mapped_column(Integer, nullable=False)
    end_line: Mapped[int] = mapped_column(Integer, nullable=False)
    docstring: Mapped[str | None] = mapped_column(Text, nullable=True)
    code_content: Mapped[str | None] = mapped_column(Text, nullable=True)

    file: Mapped["File"] = relationship("File", back_populates="symbols")


class Contributor(Base):
    __tablename__ = "contributors"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    username: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(255), nullable=True)
    avatar_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    first_seen_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    commits: Mapped[list["Commit"]] = relationship("Commit", back_populates="author_contributor")
    pull_requests: Mapped[list["PullRequest"]] = relationship("PullRequest", back_populates="author_contributor")
    issues: Mapped[list["Issue"]] = relationship("Issue", back_populates="author_contributor")
    journeys: Mapped[list["ContributorJourney"]] = relationship("ContributorJourney", back_populates="contributor", cascade="all, delete-orphan")


class ContributorJourney(Base):
    __tablename__ = "contributor_journeys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    contributor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("contributors.id", ondelete="CASCADE"), index=True, nullable=False)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    first_issue_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    first_pr_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    first_merged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    second_pr_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    total_prs: Mapped[int] = mapped_column(Integer, default=0)
    total_merged: Mapped[int] = mapped_column(Integer, default=0)
    avg_review_turnaround_hrs: Mapped[float | None] = mapped_column(Float, nullable=True)

    contributor: Mapped["Contributor"] = relationship("Contributor", back_populates="journeys")


class Commit(Base):
    __tablename__ = "commits"

    sha: Mapped[str] = mapped_column(String(64), primary_key=True)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    contributor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contributors.id", ondelete="SET NULL"), nullable=True, index=True)
    author_name: Mapped[str] = mapped_column(String(255), nullable=False)
    author_email: Mapped[str] = mapped_column(String(255), nullable=False)
    committed_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    pull_request_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("pull_requests.id", ondelete="SET NULL"), nullable=True, index=True)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="commits")
    author_contributor: Mapped[Optional["Contributor"]] = relationship("Contributor", back_populates="commits")
    pull_request: Mapped[Optional["PullRequest"]] = relationship("PullRequest", back_populates="commits")
    commit_files: Mapped[list["CommitFile"]] = relationship("CommitFile", back_populates="commit", cascade="all, delete-orphan")


class CommitFile(Base):
    __tablename__ = "commit_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    commit_sha: Mapped[str] = mapped_column(ForeignKey("commits.sha", ondelete="CASCADE"), index=True, nullable=False)
    file_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("files.id", ondelete="SET NULL"), index=True, nullable=True)
    filename: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="modified")  # added, modified, removed
    additions: Mapped[int] = mapped_column(Integer, default=0)
    deletions: Mapped[int] = mapped_column(Integer, default=0)
    patch: Mapped[str | None] = mapped_column(Text, nullable=True)

    commit: Mapped["Commit"] = relationship("Commit", back_populates="commit_files")
    file: Mapped[Optional["File"]] = relationship("File", back_populates="commit_files")


class Issue(Base):
    __tablename__ = "issues"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(String(50), default="open")  # open, closed
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contributors.id", ondelete="SET NULL"), nullable=True)
    labels: Mapped[list | None] = mapped_column(JSON, default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="issues")
    author_contributor: Mapped[Optional["Contributor"]] = relationship("Contributor", back_populates="issues")
    comments: Mapped[list["IssueComment"]] = relationship("IssueComment", back_populates="issue", cascade="all, delete-orphan")


class IssueComment(Base):
    __tablename__ = "issue_comments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    issue_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("issues.id", ondelete="CASCADE"), index=True, nullable=False)
    author_name: Mapped[str] = mapped_column(String(255), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    issue: Mapped["Issue"] = relationship("Issue", back_populates="comments")


class PullRequest(Base):
    __tablename__ = "pull_requests"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    number: Mapped[int] = mapped_column(Integer, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(512), nullable=False)
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    state: Mapped[str] = mapped_column(String(50), default="open")  # open, closed, merged
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contributors.id", ondelete="SET NULL"), nullable=True)
    is_merged: Mapped[bool] = mapped_column(Boolean, default=False)
    merged_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, index=True, nullable=False)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="pull_requests")
    author_contributor: Mapped[Optional["Contributor"]] = relationship("Contributor", back_populates="pull_requests")
    commits: Mapped[list["Commit"]] = relationship("Commit", back_populates="pull_request")
    pr_files: Mapped[list["PullRequestFile"]] = relationship("PullRequestFile", back_populates="pull_request", cascade="all, delete-orphan")
    reviews: Mapped[list["PullRequestReview"]] = relationship("PullRequestReview", back_populates="pull_request", cascade="all, delete-orphan")


class PullRequestFile(Base):
    __tablename__ = "pull_request_files"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pull_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pull_requests.id", ondelete="CASCADE"), index=True, nullable=False)
    filename: Mapped[str] = mapped_column(String(1024), nullable=False)
    status: Mapped[str] = mapped_column(String(50), default="modified")
    additions: Mapped[int] = mapped_column(Integer, default=0)
    deletions: Mapped[int] = mapped_column(Integer, default=0)
    patch: Mapped[str | None] = mapped_column(Text, nullable=True)

    pull_request: Mapped["PullRequest"] = relationship("PullRequest", back_populates="pr_files")


class PullRequestReview(Base):
    __tablename__ = "pull_request_reviews"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    pull_request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pull_requests.id", ondelete="CASCADE"), index=True, nullable=False)
    reviewer_name: Mapped[str] = mapped_column(String(255), nullable=False)
    state: Mapped[str] = mapped_column(String(50), default="COMMENTED")  # APPROVED, CHANGES_REQUESTED, COMMENTED
    body: Mapped[str | None] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    pull_request: Mapped["PullRequest"] = relationship("PullRequest", back_populates="reviews")
    comments: Mapped[list["ReviewComment"]] = relationship("ReviewComment", back_populates="review", cascade="all, delete-orphan")


class ReviewComment(Base):
    __tablename__ = "review_comments"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    review_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("pull_request_reviews.id", ondelete="CASCADE"), index=True, nullable=False)
    path: Mapped[str] = mapped_column(String(1024), nullable=False)
    line: Mapped[int | None] = mapped_column(Integer, nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    author_name: Mapped[str] = mapped_column(String(255), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    review: Mapped["PullRequestReview"] = relationship("PullRequestReview", back_populates="comments")


class Relationship(Base):
    __tablename__ = "relationships"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # repository, file, symbol, commit, pr, issue
    source_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    target_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)
    target_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    relationship_type: Mapped[RelationshipType] = mapped_column(Enum(RelationshipType, native_enum=False, length=50), index=True, nullable=False)
    is_inferred: Mapped[bool] = mapped_column(Boolean, default=False)  # Grounding discipline: inferred vs verified fact
    confidence: Mapped[float] = mapped_column(Float, default=1.0)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_relationships_source_target", "source_type", "source_id", "target_type", "target_id"),
    )


class Embedding(Base):
    __tablename__ = "embeddings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    content_type: Mapped[str] = mapped_column(String(50), index=True, nullable=False)  # code, doc, commit, issue, pr, review
    entity_id: Mapped[str] = mapped_column(String(255), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    embedding = mapped_column(Vector(1536), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="embeddings")


class RepositoryAnalysisJob(Base):
    __tablename__ = "repository_analysis_jobs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    job_type: Mapped[JobType] = mapped_column(Enum(JobType, native_enum=False, length=50), default=JobType.INGESTION, nullable=False)
    status: Mapped[JobStatus] = mapped_column(Enum(JobStatus, native_enum=False, length=50), default=JobStatus.QUEUED, nullable=False, index=True)
    progress_pct: Mapped[int] = mapped_column(Integer, default=0)
    current_step: Mapped[str | None] = mapped_column(String(255), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="analysis_jobs")


class AgentSession(Base):
    __tablename__ = "agent_sessions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    messages: Mapped[list["AgentMessage"]] = relationship("AgentMessage", back_populates="session", cascade="all, delete-orphan")


class AgentMessage(Base):
    __tablename__ = "agent_messages"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    session_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("agent_sessions.id", ondelete="CASCADE"), index=True, nullable=False)
    role: Mapped[str] = mapped_column(String(50), nullable=False)  # user, assistant, system, tool
    content: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    tool_calls_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    session: Mapped["AgentSession"] = relationship("AgentSession", back_populates="messages")


class Insight(Base):
    __tablename__ = "insights"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(50), default="architecture")  # architecture, risk, friction, bottleneck
    evidence_json: Mapped[dict | None] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="insights")


class Recommendation(Base):
    __tablename__ = "recommendations"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    repository_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("repositories.id", ondelete="CASCADE"), index=True, nullable=False)
    contributor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("contributors.id", ondelete="SET NULL"), nullable=True)
    target_type: Mapped[str] = mapped_column(String(50), nullable=False)  # issue, pull_request, module
    target_id: Mapped[str] = mapped_column(String(255), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    repository: Mapped["Repository"] = relationship("Repository", back_populates="recommendations")

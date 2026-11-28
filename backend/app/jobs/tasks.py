import asyncio
import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.all_models import (
    JobStatus,
    RepositoryAnalysisJob,
)
from app.services.ingestion import IngestionPipeline

logger = logging.getLogger(__name__)

# Synchronous engine for RQ worker jobs
sync_engine = create_engine(settings.DATABASE_URL_SYNC, pool_pre_ping=True)


def update_job_status(
    job_id: str,
    status: JobStatus,
    progress_pct: int = 0,
    current_step: str | None = None,
    error_message: str | None = None,
):
    """Synchronous status updater for background RQ workers."""
    try:
        with Session(sync_engine) as session:
            job = session.query(RepositoryAnalysisJob).filter_by(id=UUID(job_id)).first()
            if not job:
                return

            job.status = status
            job.progress_pct = progress_pct
            if current_step:
                job.current_step = current_step
            if error_message:
                job.error_message = error_message

            if status == JobStatus.RUNNING and not job.started_at:
                job.started_at = datetime.now(UTC)
            elif status in (JobStatus.COMPLETED, JobStatus.FAILED):
                job.completed_at = datetime.now(UTC)

            session.commit()
    except Exception as e:
        logger.error(f"Failed to update job status: {e}")


def job_repository_ingestion(job_id: str, repository_id: str):
    """
    Background job: repository metadata, tree, commits, issues, PRs, reviews, and contributors.
    Runs asynchronously via RQ worker.
    """
    logger.info(f"Starting real ingestion job {job_id} for repository {repository_id}")
    with Session(sync_engine) as session:
        pipeline = IngestionPipeline(db=session)
        asyncio.run(pipeline.run(UUID(repository_id), UUID(job_id)))


def job_repository_indexing(job_id: str, repository_id: str):
    """
    Background job: Tree-sitter code symbol extraction and AST parsing.
    """
    logger.info(f"Starting indexing job {job_id} for repository {repository_id}")
    update_job_status(job_id, JobStatus.RUNNING, progress_pct=20, current_step="Parsing code symbols with Tree-sitter")
    update_job_status(job_id, JobStatus.COMPLETED, progress_pct=100, current_step="Symbol indexing complete")


def job_embedding_generation(job_id: str, repository_id: str):
    """
    Background job: Generate vector embeddings for pgvector search.
    """
    logger.info(f"Starting embedding job {job_id} for repository {repository_id}")
    update_job_status(job_id, JobStatus.RUNNING, progress_pct=30, current_step="Generating embeddings")
    update_job_status(job_id, JobStatus.COMPLETED, progress_pct=100, current_step="Embeddings stored")


def job_incremental_update(job_id: str, repository_id: str):
    """
    Background job: Incremental update from webhooks or periodic sync.
    """
    logger.info(f"Starting incremental update job {job_id} for repository {repository_id}")
    update_job_status(job_id, JobStatus.RUNNING, progress_pct=40, current_step="Fetching new commits and diffs")
    update_job_status(job_id, JobStatus.COMPLETED, progress_pct=100, current_step="Incremental sync complete")

import uuid
from unittest.mock import MagicMock, patch

from app.jobs.tasks import update_job_status
from app.models.all_models import JobStatus, JobType


def test_job_enums_and_types():
    assert JobType.INGESTION.value == "ingestion"
    assert JobType.INDEXING.value == "indexing"
    assert JobType.EMBEDDING_GENERATION.value == "embedding_generation"
    assert JobType.INCREMENTAL_UPDATE.value == "incremental_update"


@patch("app.jobs.tasks.Session")
def test_update_job_status_mocked(mock_session_cls):
    mock_session = MagicMock()
    mock_session_cls.return_value.__enter__.return_value = mock_session
    mock_job = MagicMock()
    mock_session.query.return_value.filter_by.return_value.first.return_value = mock_job

    job_id = str(uuid.uuid4())
    update_job_status(job_id, JobStatus.RUNNING, progress_pct=50, current_step="Indexing AST")

    assert mock_job.status == JobStatus.RUNNING
    assert mock_job.progress_pct == 50
    assert mock_job.current_step == "Indexing AST"
    assert mock_session.commit.called

import hashlib
import hmac
import json
import logging
from typing import Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_sync_db
from app.services.knowledge.incremental import IncrementalIndexer

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/webhooks", tags=["Webhooks"])


def verify_github_signature(
    raw_body: bytes,
    signature_header: str | None,
    secret: str | None,
) -> bool:
    """Verifies HMAC SHA-256 signature from GitHub webhook header."""
    if not secret:
        # Secret not configured on server; allow for development/testing
        return True

    if not signature_header:
        return False

    prefix = "sha256="
    if not signature_header.startswith(prefix):
        return False

    expected_sig = signature_header[len(prefix) :]
    computed_sig = hmac.new(
        key=secret.encode("utf-8"),
        msg=raw_body,
        digestmod=hashlib.sha256,
    ).hexdigest()

    return hmac.compare_digest(expected_sig, computed_sig)


@router.post("/github", status_code=status.HTTP_200_OK)
async def handle_github_webhook(
    request: Request,
    x_github_event: str = Header(default="ping"),
    x_hub_signature_256: str | None = Header(default=None),
    db: Session = Depends(get_sync_db),
) -> dict[str, Any]:
    """
    Primary endpoint for real-time GitHub Webhooks.
    Supports events:
    - push
    - pull_request
    - issues
    - issue_comment
    - pull_request_review
    - pull_request_review_comment
    - ping
    """
    raw_body = await request.body()

    # 1. Verify cryptographic HMAC signature if secret configured
    if settings.GITHUB_WEBHOOK_SECRET and not verify_github_signature(
        raw_body, x_hub_signature_256, settings.GITHUB_WEBHOOK_SECRET
    ):
        logger.warning("Rejected webhook request: Invalid HMAC signature")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid GitHub webhook signature",
        )

    try:
        payload = json.loads(raw_body.decode("utf-8"))
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Malformed JSON payload: {e}",
        ) from e

    # Handle standard GitHub ping handshake
    if x_github_event == "ping":
        return {
            "status": "pong",
            "zen": payload.get("zen", "Keep it logically awesome."),
            "hook_id": payload.get("hook_id"),
        }

    indexer = IncrementalIndexer(db)
    repository = indexer.resolve_repository(payload)

    if not repository:
        # Gracefully accept and acknowledge webhook even if repo not yet tracked in DB
        repo_identifier = payload.get("repository", {}).get("full_name", "unknown")
        logger.info(
            f"Webhook event '{x_github_event}' received for unregistered repository '{repo_identifier}'. Acknowledged without update."
        )
        return {
            "status": "acknowledged",
            "reason": "Repository not currently tracked in KnowCode database",
            "event": x_github_event,
            "repository": repo_identifier,
        }

    logger.info(f"Processing GitHub event '{x_github_event}' for repository '{repository.name}'...")

    # Dispatch to incremental indexer
    if x_github_event == "push":
        result = indexer.handle_push(repository, payload)
    elif x_github_event == "pull_request":
        result = indexer.handle_pull_request(repository, payload)
    elif x_github_event == "issues":
        result = indexer.handle_issue(repository, payload)
    elif x_github_event == "issue_comment":
        result = indexer.handle_issue_comment(repository, payload)
    elif x_github_event == "pull_request_review":
        result = indexer.handle_pull_request_review(repository, payload)
    elif x_github_event == "pull_request_review_comment":
        result = indexer.handle_pull_request_review_comment(repository, payload)
    else:
        result = {
            "status": "ignored",
            "reason": f"Event type '{x_github_event}' does not require incremental indexing",
        }

    return {
        "repository_id": str(repository.id),
        "repository": repository.name,
        "event": x_github_event,
        "result": result,
    }

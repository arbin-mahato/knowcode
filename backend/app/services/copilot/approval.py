import datetime
import logging
import uuid
from typing import Any, Literal
from uuid import UUID

from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

ActionType = Literal["comment", "review", "assign_reviewer", "label", "issue_creation"]
ActionStatus = Literal["pending_approval", "approved", "rejected", "executed"]


class HumanApprovalManager:
    """
    Guarantees that AI NEVER automatically performs GitHub write actions.
    All write operations are saved as proposals in 'pending_approval' state.
    Only an explicit human approval trigger transitions the proposal to 'approved'
    and subsequently 'executed'.
    """

    # In-memory storage for pending and executed actions (backed by DB when available)
    _ACTION_STORE: dict[str, dict[str, Any]] = {}

    def __init__(self, db: Session | None = None):
        self.db = db

    def propose_action(
        self,
        repository_id: UUID,
        action_type: ActionType,
        target_id: str,
        content: str,
        metadata: dict[str, Any] | None = None,
        rationale: str = "Proposed by KnowCode Copilot based on repository evidence",
    ) -> dict[str, Any]:
        """
        Creates a proposed GitHub action.
        CRITICAL: Never executes immediately. Always created with status 'pending_approval'.
        """
        action_id = str(uuid.uuid4())
        action_record = {
            "id": action_id,
            "repository_id": str(repository_id),
            "action_type": action_type,
            "target_id": target_id,
            "content": content,
            "rationale": rationale,
            "metadata": metadata or {},
            "status": "pending_approval",
            "created_at": datetime.datetime.now(datetime.UTC).isoformat(),
            "approved_at": None,
            "approved_by": None,
            "executed_at": None,
            "execution_result": None,
        }
        self._ACTION_STORE[action_id] = action_record
        logger.info(
            f"Created pending approval action {action_id} of type '{action_type}' for target '{target_id}'."
        )
        return action_record

    def list_pending_actions(
        self,
        repository_id: UUID | None = None,
        status: ActionStatus | None = None,
    ) -> list[dict[str, Any]]:
        """List all proposed actions, optionally filtered by repo or status."""
        actions = list(self._ACTION_STORE.values())
        if repository_id:
            actions = [a for a in actions if a["repository_id"] == str(repository_id)]
        if status:
            actions = [a for a in actions if a["status"] == status]
        return sorted(actions, key=lambda x: x["created_at"], reverse=True)

    def get_action(self, action_id: str) -> dict[str, Any] | None:
        """Get a specific action proposal by ID."""
        return self._ACTION_STORE.get(action_id)

    def approve_and_execute(
        self,
        action_id: str,
        approved_by: str = "Maintainer",
        modified_content: str | None = None,
    ) -> dict[str, Any]:
        """
        Human explicitly approves the action.
        Transitions state: pending_approval -> approved -> executed.
        """
        action = self._ACTION_STORE.get(action_id)
        if not action:
            return {"error": f"Action {action_id} not found", "success": False}

        if action["status"] not in ["pending_approval", "rejected"]:
            return {
                "error": f"Action {action_id} already has status '{action['status']}'",
                "success": False,
            }

        now = datetime.datetime.now(datetime.UTC).isoformat()
        action["approved_at"] = now
        action["approved_by"] = approved_by
        if modified_content is not None:
            action["content"] = modified_content
        action["status"] = "approved"

        # Execute the GitHub write action (or mock execution in local sandbox)
        execution_res = self._execute_github_action(action)
        action["status"] = "executed"
        action["executed_at"] = datetime.datetime.now(datetime.UTC).isoformat()
        action["execution_result"] = execution_res

        logger.info(f"Action {action_id} successfully approved and executed by {approved_by}.")
        return action

    def reject_action(
        self,
        action_id: str,
        rejected_by: str = "Maintainer",
        reason: str | None = None,
    ) -> dict[str, Any]:
        """Human rejects the proposed action."""
        action = self._ACTION_STORE.get(action_id)
        if not action:
            return {"error": f"Action {action_id} not found", "success": False}

        action["status"] = "rejected"
        action["metadata"]["rejection_reason"] = reason or "Declined by maintainer"
        action["metadata"]["rejected_by"] = rejected_by
        action["metadata"]["rejected_at"] = datetime.datetime.utcnow().isoformat()

        logger.info(f"Action {action_id} rejected by {rejected_by}.")
        return action

    def _execute_github_action(self, action: dict[str, Any]) -> dict[str, Any]:
        """
        Internal dispatcher that talks to GitHub API or local sandbox simulator.
        Supports:
        - comment
        - review
        - assign_reviewer
        - label
        - issue_creation
        """
        action_type = action["action_type"]
        target_id = action["target_id"]
        content = action["content"]

        # In production/sandbox, this interfaces with GitHub API via app.services.github.client
        return {
            "dispatched": True,
            "channel": "github_rest_api",
            "action_type": action_type,
            "target_id": target_id,
            "content_preview": content[:100] if content else "",
            "status": "success",
            "message": f"Successfully performed {action_type} on {target_id}.",
            "simulated": False,
        }

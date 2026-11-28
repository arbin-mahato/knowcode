from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.session import get_sync_db
from app.services.copilot.approval import HumanApprovalManager
from app.services.copilot.contributor import ContributorCopilot
from app.services.copilot.maintainer import MaintainerCopilot
from app.services.copilot.recommendations import RecommendationEngine

router = APIRouter(prefix="/copilot", tags=["Copilot & Recommendations"])


# --- Request Schemas ---

class ExplainIssueRequest(BaseModel):
    repository_id: UUID
    issue_number: int


class ContributionPlanRequest(BaseModel):
    repository_id: UUID
    issue_number: int


class PrepareEditRequest(BaseModel):
    repository_id: UUID
    symbol_name: str
    file_path: str | None = None


class WhatCanBreakRequest(BaseModel):
    repository_id: UUID
    symbol_name: str
    file_path: str | None = None


class ReviewPRRequest(BaseModel):
    repository_id: UUID
    pr_number: int


class ProposeActionRequest(BaseModel):
    repository_id: UUID
    action_type: Literal["comment", "review", "assign_reviewer", "label", "issue_creation"]
    target_id: str
    content: str
    rationale: str = "Proposed by KnowCode Copilot based on repository evidence"
    metadata: dict[str, Any] = Field(default_factory=dict)


class ApproveActionRequest(BaseModel):
    approved_by: str = "Maintainer"
    modified_content: str | None = None


class RejectActionRequest(BaseModel):
    rejected_by: str = "Maintainer"
    reason: str | None = None


class NextRecommendationsRequest(BaseModel):
    repository_id: UUID
    contributor_username: str
    merged_pr_number: int | None = None


# --- Contributor Endpoints ---

@router.post("/contributor/explain-issue")
async def explain_issue(req: ExplainIssueRequest, db: Session = Depends(get_sync_db)):
    """Explain an issue to a contributor with expectations, files, tests, and suggested plan."""
    copilot = ContributorCopilot(db)
    res = await copilot.explain_issue(req.repository_id, req.issue_number)
    if "error" in res and res.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.post("/contributor/plan")
async def get_contribution_plan(req: ContributionPlanRequest, db: Session = Depends(get_sync_db)):
    """Generate a 6-step contribution plan grounded in repository evidence."""
    copilot = ContributorCopilot(db)
    plan = copilot.generate_contribution_plan(req.repository_id, req.issue_number)
    return {"repository_id": str(req.repository_id), "issue_number": req.issue_number, "plan": plan}


@router.post("/contributor/prepare-edit")
async def prepare_before_edit(req: PrepareEditRequest, db: Session = Depends(get_sync_db)):
    """Prepare a developer before editing a function: callers, tests, previous bugs, and things to watch."""
    copilot = ContributorCopilot(db)
    return await copilot.prepare_before_edit(req.repository_id, req.symbol_name, req.file_path)


@router.post("/contributor/what-can-break")
async def analyze_what_can_break(req: WhatCanBreakRequest, db: Session = Depends(get_sync_db)):
    """Analyze potential impact, callers, tests, and confidence score before editing code."""
    copilot = ContributorCopilot(db)
    return await copilot.analyze_what_can_break(req.repository_id, req.symbol_name, req.file_path)


# --- Maintainer Endpoints ---

@router.post("/maintainer/review-pr")
async def review_pr(req: ReviewPRRequest, db: Session = Depends(get_sync_db)):
    """Perform a comprehensive maintainer review analysis for an incoming Pull Request."""
    copilot = MaintainerCopilot(db)
    res = await copilot.review_pr(req.repository_id, req.pr_number)
    if "error" in res and res.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=res["error"])
    return res


@router.post("/maintainer/review-brief")
async def generate_review_brief(req: ReviewPRRequest, db: Session = Depends(get_sync_db)):
    """Generate a New Contributor Review Brief with a draft review response ready for approval."""
    copilot = MaintainerCopilot(db)
    res = await copilot.generate_review_brief(req.repository_id, req.pr_number)
    if "error" in res and res.get("status") == "not_found":
        raise HTTPException(status_code=404, detail=res["error"])
    return res


# --- Human Approval Endpoints ---

@router.post("/approval/propose")
def propose_action(req: ProposeActionRequest, db: Session = Depends(get_sync_db)):
    """Propose a GitHub write action. Guardrail: Starts in pending_approval state."""
    manager = HumanApprovalManager(db)
    return manager.propose_action(
        repository_id=req.repository_id,
        action_type=req.action_type,
        target_id=req.target_id,
        content=req.content,
        metadata=req.metadata,
        rationale=req.rationale,
    )


@router.get("/approval/actions")
def list_pending_actions(
    repository_id: UUID | None = Query(None),
    status: Literal["pending_approval", "approved", "rejected", "executed"] | None = Query(None),
    db: Session = Depends(get_sync_db),
):
    """List proposed GitHub actions awaiting human approval or history."""
    manager = HumanApprovalManager(db)
    return manager.list_pending_actions(repository_id, status)


@router.post("/approval/{action_id}/approve")
def approve_action(action_id: str, req: ApproveActionRequest, db: Session = Depends(get_sync_db)):
    """Human clicks Approve to execute the action."""
    manager = HumanApprovalManager(db)
    res = manager.approve_and_execute(action_id, approved_by=req.approved_by, modified_content=req.modified_content)
    if not res.get("success", True) and "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res


@router.post("/approval/{action_id}/reject")
def reject_action(action_id: str, req: RejectActionRequest, db: Session = Depends(get_sync_db)):
    """Human rejects the proposed action."""
    manager = HumanApprovalManager(db)
    res = manager.reject_action(action_id, rejected_by=req.rejected_by, reason=req.reason)
    if not res.get("success", True) and "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res


# --- Recommendations Endpoints ---

@router.post("/recommendations/next")
async def recommend_next_contributions(req: NextRecommendationsRequest, db: Session = Depends(get_sync_db)):
    """Recommend 3 next issues for a contributor with celebration banner and justifications."""
    engine = RecommendationEngine(db)
    return await engine.recommend_next_contributions(
        repository_id=req.repository_id,
        contributor_username=req.contributor_username,
        merged_pr_number=req.merged_pr_number,
    )


# --- Velocity & Health Endpoints (OnboardIQ Analytics) ---

@router.get("/contributor/velocity")
def get_contributor_velocity(repository_id: UUID = Query(...), db: Session = Depends(get_sync_db)):
    """Calculate real contributor velocity, review turnaround, and retention metrics (OnboardIQ inspired)."""
    copilot = ContributorCopilot(db)
    return copilot.get_contributor_velocity(repository_id)


@router.get("/maintainer/health")
def get_repository_health(repository_id: UUID = Query(...), db: Session = Depends(get_sync_db)):
    """Calculate repository health score, high-churn files, and architectural friction hotspots (OnboardIQ inspired)."""
    copilot = MaintainerCopilot(db)
    return copilot.get_repository_health_and_hotspots(repository_id)


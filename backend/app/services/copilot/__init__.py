"""
KnowCode Copilot & Recommendations Engine
- Contributor Copilot (Issue explainer, 6-step planner, Prepare me before I edit, What can break)
- Maintainer Copilot (PR review assistant, Review brief, Draft response)
- Human Approval Workflow (AI proposals require explicit human approval before execution)
- Next Contribution Recommendations (Subsystem, difficulty, beginner-friendly matching)
"""

from app.services.copilot.approval import HumanApprovalManager
from app.services.copilot.contributor import ContributorCopilot
from app.services.copilot.maintainer import MaintainerCopilot
from app.services.copilot.recommendations import RecommendationEngine

__all__ = [
    "ContributorCopilot",
    "MaintainerCopilot",
    "HumanApprovalManager",
    "RecommendationEngine",
]

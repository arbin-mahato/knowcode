import datetime
import uuid

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.all_models import (
    Base,
    Commit,
    Contributor,
    File,
    Issue,
    PullRequest,
    Repository,
    Symbol,
)
from app.services.copilot.approval import HumanApprovalManager
from app.services.copilot.contributor import ContributorCopilot
from app.services.copilot.maintainer import MaintainerCopilot
from app.services.copilot.recommendations import RecommendationEngine


@pytest.fixture
def copilot_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


@pytest.fixture
def seeded_repo(copilot_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/facebook/react",
        owner="facebook",
        name="react",
        default_branch="main",
    )
    copilot_db.add(repo)
    copilot_db.flush()

    f1 = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="packages/react-reconciler/src/ReactFiberWorkLoop.js",
        language="javascript",
    )
    f_test = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="packages/react-reconciler/__tests__/ReactFiberWorkLoop-test.js",
        language="javascript",
    )
    copilot_db.add_all([f1, f_test])
    copilot_db.flush()

    sym = Symbol(
        id=uuid.uuid4(),
        file_id=f1.id,
        name="sortRecords",
        symbol_type="function",
        start_line=145,
        end_line=160,
        signature="function sortRecords(records, compareFn)",
        docstring="Sorts pending update records deterministically.",
        code_content="function sortRecords(records, compareFn) { return records.slice().sort(compareFn); }",
    )
    copilot_db.add(sym)

    contributor = Contributor(
        id=uuid.uuid4(),
        username="alice",
        email="alice@react.internal",
    )
    copilot_db.add(contributor)
    copilot_db.flush()

    issue = Issue(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=70,
        title="Pipeline records disorder under high frequency dispatches",
        body="When updates are queued at identical timestamps, records arrive out of order in sortRecords.",
        state="open",
        author_id=contributor.id,
        labels=["bug", "reconciler"],
        created_at=datetime.datetime.now(datetime.UTC),
    )
    copilot_db.add(issue)

    pr = PullRequest(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=88,
        title="fix: prevent out-of-order records in pipeline (#70)",
        body="Introduces sortRecords() to guarantee deterministic order. Fixes #70.",
        state="closed",
        is_merged=True,
        author_id=contributor.id,
        created_at=datetime.datetime.now(datetime.UTC),
    )
    copilot_db.add(pr)

    commit = Commit(
        sha="998877665544aabb",
        repository_id=repo.id,
        contributor_id=contributor.id,
        author_name="alice",
        author_email="alice@react.internal",
        message="fix: prevent out-of-order records in pipeline (#88)",
        committed_at=datetime.datetime.now(datetime.UTC),
    )
    copilot_db.add(commit)

    copilot_db.commit()
    return repo


# --- 1. Test Contributor Issue Explanation ---

@pytest.mark.asyncio
async def test_contributor_issue_explanation(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    res = await copilot.explain_issue(seeded_repo.id, 70)

    assert res["issue_number"] == 70
    assert "issue_summary" in res
    assert res["issue_summary"]["title"] == "Pipeline records disorder under high frequency dispatches"
    assert len(res["what_the_project_expects"]) >= 3
    assert len(res["relevant_files"]) >= 1
    assert "relevant_functions" in res
    assert "historical_context" in res
    assert "similar_prs" in res
    assert "important_tests" in res
    assert len(res["suggested_plan"]) == 6
    assert "possible_impact" in res


# --- 2. Test Contribution Planner (6 Steps based on Evidence) ---

def test_contribution_planner_steps(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    plan = copilot.generate_contribution_plan(seeded_repo.id, 70)

    assert len(plan) == 6
    expected_titles = [
        "Understand issue",
        "Inspect relevant code",
        "Read related PR",
        "Inspect tests",
        "Implement",
        "Run tests",
    ]
    for i, step in enumerate(plan):
        assert step["step"] == i + 1
        assert step["title"] == expected_titles[i]
        assert "action_items" in step
        assert len(step["action_items"]) >= 1


# --- 3. Test Prepare Me Before I Edit ---

@pytest.mark.asyncio
async def test_prepare_before_edit(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    res = await copilot.prepare_before_edit(seeded_repo.id, "sortRecords")

    assert res["symbol_name"] == "sortRecords"
    assert "purpose" in res
    assert "dependencies" in res
    assert "important_callers" in res
    assert "history" in res
    assert "previous_bugs" in res
    assert "related_prs" in res
    assert "important_tests" in res
    assert len(res["things_to_watch"]) >= 3
    assert "conflict_risks" in res
    assert "churn_level" in res["conflict_risks"]
    assert "warnings" in res["conflict_risks"]
    assert len(res["security_guardrails"]) >= 3
    assert len(res["checklist"]) >= 4
    assert len(res["verification_commands"]) >= 2


# --- 4. Test What Can Break Analysis ---

@pytest.mark.asyncio
async def test_what_can_break_analysis(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    res = await copilot.analyze_what_can_break(seeded_repo.id, "sortRecords")

    assert "potential_impact" in res
    assert "evidence" in res
    assert "confidence" in res
    assert 0.0 <= res["confidence"]["score"] <= 1.0
    assert res["confidence"]["level"] in ["High", "Medium", "Low"]
    assert "callers" in res["evidence"]
    assert "tests" in res["evidence"]


# --- 5. Test Maintainer Review Brief & First-Time Contributor ---

@pytest.mark.asyncio
async def test_maintainer_review_brief(copilot_db: Session, seeded_repo: Repository):
    maintainer = MaintainerCopilot(copilot_db)
    brief = await maintainer.generate_review_brief(seeded_repo.id, 88)

    assert brief["pr_number"] == 88
    assert "contributor_context" in brief
    assert "contribution_summary" in brief
    assert "issue_context" in brief
    assert "changed_files" in brief
    assert "historical_context" in brief
    assert "similar_prs" in brief
    assert "potential_review_points" in brief
    assert "draft_review_response" in brief
    assert brief["requires_human_approval"] is True


# --- 6. Test Human Approval Workflow (AI NEVER Writes Automatically) ---

def test_human_approval_workflow(copilot_db: Session, seeded_repo: Repository):
    manager = HumanApprovalManager(copilot_db)

    # 1. AI proposes an action
    action = manager.propose_action(
        repository_id=seeded_repo.id,
        action_type="review",
        target_id="PR #88",
        content="Looks great! Verified test coverage for sortRecords.",
        rationale="All tests pass and no regression detected.",
    )
    assert action["status"] == "pending_approval"
    action_id = action["id"]

    # 2. Verify pending in list
    pending = manager.list_pending_actions(seeded_repo.id, status="pending_approval")
    assert any(a["id"] == action_id for a in pending)

    # 3. Human clicks Approve
    approved = manager.approve_and_execute(action_id, approved_by="MaintainerAlex")
    assert approved["status"] == "executed"
    assert approved["approved_by"] == "MaintainerAlex"
    assert approved["execution_result"]["status"] == "success"


# --- 7. Test Next Contribution Recommendations ---

@pytest.mark.asyncio
async def test_recommendations_engine(copilot_db: Session, seeded_repo: Repository):
    engine = RecommendationEngine(copilot_db)
    res = await engine.recommend_next_contributions(
        repository_id=seeded_repo.id,
        contributor_username="alice",
        merged_pr_number=88,
    )

    assert "celebration" in res
    assert "Your" in res["celebration"]["headline"]
    assert "contribution" in res["celebration"]["headline"]
    assert "merged" in res["celebration"]["headline"]
    assert len(res["recommendations"]) == 3

    for rec in res["recommendations"]:
        assert "issue_number" in rec
        assert "title" in rec
        assert "difficulty" in rec
        assert "subsystem" in rec
        assert "labels" in rec
        assert rec["reason"].startswith("Recommended because")


# --- 8. Test Uncertain Evidence Handling ---

@pytest.mark.asyncio
async def test_uncertain_evidence_graceful_handling(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    # Query non-existent symbol in repository
    res = await copilot.analyze_what_can_break(seeded_repo.id, "completelyUnknownFunction_xyz")

    assert "potential_impact" in res
    assert "confidence" in res
    # Confidence must reflect limited evidence gracefully
    assert res["confidence"]["score"] <= 0.60
    assert "conservative heuristics applied" in res["confidence"]["rationale"].lower()


# --- 9. Test Contributor Velocity & Analytics (OnboardIQ style) ---

def test_contributor_velocity(copilot_db: Session, seeded_repo: Repository):
    copilot = ContributorCopilot(copilot_db)
    res = copilot.get_contributor_velocity(seeded_repo.id)

    assert "total_contributors" in res
    assert "active_core" in res
    assert "review_turnaround_hrs" in res
    assert "first_timer_retention_pct" in res
    assert "monthly_velocity_pct" in res
    assert "monthly_breakdown" in res
    assert len(res["monthly_breakdown"]) == 6
    assert res["total_contributors"] >= 1


# --- 10. Test Maintainer Health & Bottlenecks ---

def test_maintainer_health_and_hotspots(copilot_db: Session, seeded_repo: Repository):
    copilot = MaintainerCopilot(copilot_db)
    res = copilot.get_repository_health_and_hotspots(seeded_repo.id)

    assert "health_score" in res
    assert 60 <= res["health_score"] <= 100
    assert "high_risk_files_count" in res
    assert "hotspots" in res
    assert isinstance(res["hotspots"], list)
    assert len(res["hotspots"]) >= 1
    assert "severity" in res["hotspots"][0]
    assert "recommendation" in res["hotspots"][0]


import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.models.all_models import (
    Base,
    Commit,
    CommitFile,
    File,
    Issue,
    IssueComment,
    PullRequest,
    PullRequestFile,
    PullRequestReview,
    Relationship,
    RelationshipType,
    Repository,
    Symbol,
)
from app.services.agent.tools import AgentTools


@pytest.fixture
def tools_db():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session


def test_agent_tools_suite(tools_db: Session):
    repo = Repository(
        id=uuid.uuid4(),
        url="https://github.com/testowner/testrepo",
        owner="testowner",
        name="testrepo",
        default_branch="main",
    )
    tools_db.add(repo)
    tools_db.flush()

    # Files
    f_code = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="src/utils.py",
        language="python",
    )
    f_test = File(
        id=uuid.uuid4(),
        repository_id=repo.id,
        path="tests/test_utils.py",
        language="python",
    )
    tools_db.add_all([f_code, f_test])
    tools_db.flush()

    # Symbols
    s_class = Symbol(
        id=uuid.uuid4(),
        file_id=f_code.id,
        name="DataManager",
        symbol_type="class",
        start_line=1,
        end_line=3,
        signature="class DataManager",
        code_content="class DataManager:\n    def sortRecords(self, items):\n        return sorted(items)\n",
    )
    s_method = Symbol(
        id=uuid.uuid4(),
        file_id=f_code.id,
        name="sortRecords",
        symbol_type="method",
        start_line=2,
        end_line=3,
        signature="def sortRecords(self, items)",
        code_content="    def sortRecords(self, items):\n        return sorted(items)\n",
    )
    tools_db.add_all([s_class, s_method])

    # Commits (sha is primary key, author_email is required)
    c1 = Commit(
        sha="1111222233334444",
        repository_id=repo.id,
        message="feat(utils): add sortRecords helper",
        author_name="Dev Arbin",
        author_email="arbin@test.com",
        committed_at=datetime.now(UTC),
    )
    tools_db.add(c1)
    tools_db.flush()

    cf = CommitFile(
        id=uuid.uuid4(),
        commit_sha=c1.sha,
        filename="src/utils.py",
        status="modified",
        additions=5,
        deletions=0,
        patch="@@ -1,2 +1,3 @@\n+    def sortRecords(self, items):",
    )
    tools_db.add(cf)

    # Pull Request & Review
    pr = PullRequest(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=10,
        title="Add sorting functionality",
        body="Closes #5 by adding sortRecords",
        state="closed",
        is_merged=True,
        created_at=datetime.now(UTC),
    )
    tools_db.add(pr)
    tools_db.flush()

    # Link commit to PR
    c1.pull_request_id = pr.id

    prf = PullRequestFile(
        id=uuid.uuid4(),
        pull_request_id=pr.id,
        filename="src/utils.py",
        status="modified",
        additions=5,
        deletions=0,
        patch="@@ -1,2 +1,3 @@\n+    def sortRecords(self, items):",
    )
    pr_review = PullRequestReview(
        id=uuid.uuid4(),
        pull_request_id=pr.id,
        reviewer_name="reviewer_bob",
        state="APPROVED",
        body="LGTM, clean sorting implementation.",
        submitted_at=datetime.now(UTC),
    )
    tools_db.add_all([prf, pr_review])

    # Issue & Comment
    iss = Issue(
        id=uuid.uuid4(),
        repository_id=repo.id,
        number=5,
        title="Need fast sorting for records",
        body="Users report records are out of order.",
        state="closed",
        created_at=datetime.now(UTC),
    )
    tools_db.add(iss)
    tools_db.flush()

    ic = IssueComment(
        id=uuid.uuid4(),
        issue_id=iss.id,
        author_name="devarbin",
        body="Working on a fix in PR #10",
        created_at=datetime.now(UTC),
    )
    tools_db.add(ic)

    # Relationships
    rel_fix = Relationship(
        id=uuid.uuid4(),
        repository_id=repo.id,
        source_type="pull_request",
        source_id=str(pr.number),
        target_type="issue",
        target_id=str(iss.number),
        relationship_type=RelationshipType.FIXES,
        confidence=1.0,
    )
    rel_test = Relationship(
        id=uuid.uuid4(),
        repository_id=repo.id,
        source_type="tests/test_utils.py",
        source_id="tests/test_utils.py",
        target_type="src/utils.py",
        target_id="src/utils.py",
        relationship_type=RelationshipType.TESTED_BY,
        confidence=0.95,
    )
    tools_db.add_all([rel_fix, rel_test])
    tools_db.commit()

    tools = AgentTools(tools_db)

    # 1. search_code
    code_res = tools.search_code(repo.id, "sortRecords")
    assert len(code_res) >= 1
    assert code_res[0]["path"] == "src/utils.py"

    # 2. get_file
    f_res = tools.get_file(repo.id, "src/utils.py", start_line=2, end_line=3)
    assert f_res is not None
    assert "sortRecords" in f_res["content"]

    # 3. find_symbol
    sym_res = tools.find_symbol(repo.id, "sortRecords")
    assert len(sym_res) == 1
    assert sym_res[0]["name"] == "sortRecords"

    # 4. get_function_context
    fn_ctx = tools.get_function_context(repo.id, "sortRecords")
    assert fn_ctx is not None
    assert fn_ctx["symbol"]["name"] == "sortRecords"

    # 5. get_class_context
    cls_ctx = tools.get_class_context(repo.id, "DataManager")
    assert cls_ctx is not None
    assert len(cls_ctx["methods"]) >= 1

    # 6. search_commits
    commits = tools.search_commits(repo.id, query="sortRecords")
    assert len(commits) == 1
    assert commits[0]["sha"] == "1111222233334444"

    # 7. get_commit
    commit_detail = tools.get_commit(repo.id, "1111222233334444")
    assert commit_detail is not None
    assert len(commit_detail["files"]) == 1

    # 8. get_commit_diff
    diffs = tools.get_commit_diff(repo.id, "1111222233334444")
    assert len(diffs) == 1
    assert "sortRecords" in diffs[0]["patch"]

    # 9. search_pull_requests
    prs = tools.search_pull_requests(repo.id, query="sorting")
    assert len(prs) == 1
    assert prs[0]["number"] == 10

    # 10. get_pull_request
    pr_detail = tools.get_pull_request(repo.id, 10)
    assert pr_detail is not None
    assert pr_detail["is_merged"] is True

    # 11. get_pull_request_diff
    pr_diffs = tools.get_pull_request_diff(repo.id, 10)
    assert len(pr_diffs) == 1

    # 12. get_pull_request_reviews
    reviews = tools.get_pull_request_reviews(repo.id, 10)
    assert len(reviews) == 1
    assert reviews[0]["author"] == "reviewer_bob"

    # 13. search_issues
    issues = tools.search_issues(repo.id, query="sorting")
    assert len(issues) == 1
    assert issues[0]["number"] == 5

    # 14. get_issue
    issue_detail = tools.get_issue(repo.id, 5)
    assert issue_detail is not None
    assert issue_detail["title"] == "Need fast sorting for records"

    # 15. get_issue_comments
    comments = tools.get_issue_comments(repo.id, 5)
    assert len(comments) == 1
    assert "PR #10" in comments[0]["body"]

    # 16. find_related_files
    rel_files = tools.find_related_files(repo.id, "src/utils.py")
    assert len(rel_files) >= 1

    # 17. find_related_symbols
    rel_symbols = tools.find_related_symbols(repo.id, "sortRecords")
    assert isinstance(rel_symbols, list)

    # 18. find_related_commits
    rel_commits = tools.find_related_commits(repo.id, file_path="src/utils.py")
    assert len(rel_commits) == 1

    # 19. find_related_prs
    rel_prs = tools.find_related_prs(repo.id, commit_sha="1111222233334444")
    assert len(rel_prs) == 1
    assert rel_prs[0]["number"] == 10

    # 20. find_related_issues
    rel_issues = tools.find_related_issues(repo.id, pr_number=10)
    assert len(rel_issues) == 1
    assert rel_issues[0]["number"] == 5

    # 21. find_similar_code
    sim_code = tools.find_similar_code(repo.id, "sortRecords")
    assert isinstance(sim_code, list)

    # 22. find_similar_changes
    sim_changes = tools.find_similar_changes(repo.id, "src/utils.py")
    assert isinstance(sim_changes, list)

    # 23. get_history_timeline
    timeline = tools.get_history_timeline(repo.id, symbol_name="sortRecords")
    assert len(timeline) >= 1

    # 24. build_provenance_graph
    prov_subgraph = tools.build_provenance_graph(repo.id, symbol_name="sortRecords")
    assert "root" in prov_subgraph
    assert "edges" in prov_subgraph

    # 25. find_tests
    found_tests = tools.find_tests(repo.id, symbol_name="sortRecords", file_path="src/utils.py")
    assert len(found_tests) >= 1
    assert any("test_utils.py" in t["test_file"] for t in found_tests)

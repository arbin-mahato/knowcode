from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.all_models import (
    Commit,
    File,
    Issue,
    PullRequest,
    PullRequestReview,
    Relationship,
    RelationshipType,
    Repository,
    Symbol,
)


class ProvenanceGraphBuilder:
    """
    Constructs provenance graphs (nodes, edges, metadata) for symbols and repositories:
    Issue -> PR -> Commit -> File -> Symbol -> Tests
    """

    def __init__(self, db: Session):
        self.db = db

    def build_symbol_provenance(self, repository_id: UUID, symbol_id: UUID) -> dict[str, Any]:
        repo = self.db.query(Repository).filter_by(id=repository_id).first()
        symbol = self.db.query(Symbol).filter_by(id=symbol_id).first()
        if not symbol:
            return {"nodes": [], "edges": [], "metadata": {"error": "Symbol not found"}}

        file_obj = self.db.query(File).filter_by(id=symbol.file_id).first()

        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []
        node_ids: set[str] = set()

        def add_node(id_str: str, label: str, node_type: str, data: dict | None = None):
            if id_str not in node_ids:
                node_ids.add(id_str)
                nodes.append({
                    "id": id_str,
                    "label": label,
                    "type": node_type,
                    "data": data or {},
                })

        def add_edge(src: str, tgt: str, rel_type: str, label: str | None = None):
            edges.append({
                "id": f"e_{src}_{tgt}_{rel_type}",
                "source": src,
                "target": tgt,
                "relationship": rel_type,
                "label": label or rel_type,
            })

        # 1. Symbol Node (Focus)
        sym_node_id = f"symbol_{symbol.id}"
        add_node(
            sym_node_id,
            symbol.name,
            "Function" if symbol.symbol_type in ("function", "method") else "Class",
            {
                "symbol_id": str(symbol.id),
                "signature": symbol.signature,
                "start_line": symbol.start_line,
                "end_line": symbol.end_line,
                "docstring": symbol.docstring,
            },
        )

        # 2. File Node
        if file_obj:
            file_node_id = f"file_{file_obj.id}"
            add_node(
                file_node_id,
                file_obj.path,
                "File",
                {"path": file_obj.path, "language": file_obj.language},
            )
            add_edge(file_node_id, sym_node_id, "CONTAINS", "contains")

            # Check Tests for File
            test_rels = (
                self.db.query(Relationship)
                .filter_by(
                    repository_id=repository_id,
                    source_type="file",
                    source_id=str(file_obj.id),
                    relationship_type=RelationshipType.TESTED_BY,
                )
                .all()
            )
            for tr in test_rels:
                test_file = self.db.query(File).filter_by(id=UUID(tr.target_id)).first()
                if test_file:
                    t_node_id = f"file_{test_file.id}"
                    add_node(t_node_id, test_file.path, "Test", {"path": test_file.path})
                    add_edge(sym_node_id, t_node_id, "TESTED_BY", "tested by")

        # 3. Commits touching Symbol
        sym_rels = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                source_type="symbol",
                source_id=str(symbol.id),
            )
            .all()
        )

        for sr in sym_rels:
            commit_sha = sr.target_id
            commit = self.db.query(Commit).filter_by(sha=commit_sha).first()
            if not commit:
                continue

            commit_node_id = f"commit_{commit.sha[:8]}"
            c_url = f"{repo.url}/commit/{commit.sha}" if repo else ""
            add_node(
                commit_node_id,
                f"Commit {commit.sha[:7]}: {commit.message.splitlines()[0][:40]}",
                "Commit",
                {
                    "sha": commit.sha,
                    "author": commit.author_name,
                    "date": commit.committed_at.isoformat(),
                    "message": commit.message,
                    "url": c_url,
                },
            )
            add_edge(commit_node_id, sym_node_id, sr.relationship_type.value, sr.relationship_type.value.lower())

            # 4. Pull Requests connected to this commit
            c_prs = (
                self.db.query(Relationship)
                .filter_by(
                    repository_id=repository_id,
                    source_type="commit",
                    source_id=commit.sha,
                    relationship_type=RelationshipType.TOUCHES,
                )
                .all()
            )
            for cp in c_prs:
                pr = self.db.query(PullRequest).filter_by(id=UUID(cp.target_id)).first()
                if not pr:
                    continue

                pr_node_id = f"pr_{pr.number}"
                pr_url = f"{repo.url}/pull/{pr.number}" if repo else ""
                add_node(
                    pr_node_id,
                    f"PR #{pr.number}: {pr.title[:40]}",
                    "PullRequest",
                    {
                        "number": pr.number,
                        "title": pr.title,
                        "state": pr.state,
                        "is_merged": pr.is_merged,
                        "url": pr_url,
                    },
                )
                add_edge(pr_node_id, commit_node_id, "TOUCHES", "touches")

                # Reviews for PR
                reviews = self.db.query(PullRequestReview).filter_by(pull_request_id=pr.id).all()
                for rev in reviews[:3]:
                    rev_node_id = f"review_{rev.id}"
                    add_node(
                        rev_node_id,
                        f"Review by @{rev.reviewer_name} ({rev.state})",
                        "Review",
                        {"reviewer": rev.reviewer_name, "state": rev.state},
                    )
                    add_edge(rev_node_id, pr_node_id, "REVIEWED_IN", "reviewed in")

                # 5. Issues closed or referenced by PR
                pr_issues = (
                    self.db.query(Relationship)
                    .filter_by(
                        repository_id=repository_id,
                        source_type="pull_request",
                        source_id=str(pr.id),
                    )
                    .all()
                )
                for pi in pr_issues:
                    issue = self.db.query(Issue).filter_by(id=UUID(pi.target_id)).first()
                    if not issue:
                        continue

                    issue_node_id = f"issue_{issue.number}"
                    issue_url = f"{repo.url}/issues/{issue.number}" if repo else ""
                    add_node(
                        issue_node_id,
                        f"Issue #{issue.number}: {issue.title[:40]}",
                        "Issue",
                        {
                            "number": issue.number,
                            "title": issue.title,
                            "state": issue.state,
                            "url": issue_url,
                        },
                    )
                    add_edge(issue_node_id, pr_node_id, pi.relationship_type.value, pi.relationship_type.value.lower())

        # 6. Function-to-Function Call Hierarchy (CALLS edges)
        # Outgoing calls: callees that this symbol calls
        outgoing_calls = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                source_type="symbol",
                source_id=str(symbol.id),
                relationship_type=RelationshipType.CALLS,
            )
            .all()
        )
        for oc in outgoing_calls:
            try:
                callee_sym = self.db.query(Symbol).filter_by(id=UUID(oc.target_id)).first()
                if callee_sym:
                    c_node_id = f"symbol_{callee_sym.id}"
                    c_file = self.db.query(File).filter_by(id=callee_sym.file_id).first()
                    add_node(
                        c_node_id,
                        callee_sym.name,
                        "Function" if callee_sym.symbol_type in ("function", "method") else "Class",
                        {
                            "symbol_id": str(callee_sym.id),
                            "signature": callee_sym.signature,
                            "file": c_file.path if c_file else "",
                            "start_line": callee_sym.start_line,
                            "end_line": callee_sym.end_line,
                        },
                    )
                    add_edge(sym_node_id, c_node_id, "CALLS", "calls")
            except Exception:
                pass

        # Incoming calls: callers that invoke this symbol
        incoming_calls = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                target_type="symbol",
                target_id=str(symbol.id),
                relationship_type=RelationshipType.CALLS,
            )
            .all()
        )
        for ic in incoming_calls:
            try:
                caller_sym = self.db.query(Symbol).filter_by(id=UUID(ic.source_id)).first()
                if caller_sym:
                    cr_node_id = f"symbol_{caller_sym.id}"
                    cr_file = self.db.query(File).filter_by(id=caller_sym.file_id).first()
                    add_node(
                        cr_node_id,
                        caller_sym.name,
                        "Function" if caller_sym.symbol_type in ("function", "method") else "Class",
                        {
                            "symbol_id": str(caller_sym.id),
                            "signature": caller_sym.signature,
                            "file": cr_file.path if cr_file else "",
                            "start_line": caller_sym.start_line,
                            "end_line": caller_sym.end_line,
                        },
                    )
                    add_edge(cr_node_id, sym_node_id, "CALLS", "calls")
            except Exception:
                pass

        return {
            "symbol": {
                "id": str(symbol.id),
                "name": symbol.name,
                "symbol_type": symbol.symbol_type,
                "signature": symbol.signature,
                "file": file_obj.path if file_obj else "",
            },
            "nodes": nodes,
            "edges": edges,
            "metadata": {
                "total_nodes": len(nodes),
                "total_edges": len(edges),
            },
        }

    def get_impact_radius(self, repository_id: UUID, symbol_name_or_id: str, max_depth: int = 2) -> dict[str, Any]:
        """
        BFS impact radius calculation along the structural call graph.
        Finds all callers, callees, and tests that could break if this symbol changes.
        """
        # Resolve target symbol
        symbol = None
        try:
            symbol = self.db.query(Symbol).join(File).filter(File.repository_id == repository_id, Symbol.id == UUID(symbol_name_or_id)).first()
        except Exception:
            pass
        if not symbol:
            symbol = self.db.query(Symbol).join(File).filter(File.repository_id == repository_id, Symbol.name == symbol_name_or_id).first()
        if not symbol:
            # Fallback suffix match e.g. "getSchema"
            symbol = self.db.query(Symbol).join(File).filter(File.repository_id == repository_id, Symbol.name.like(f"%{symbol_name_or_id}%")).first()

        if not symbol:
            return {
                "symbol": symbol_name_or_id,
                "risk_level": "low",
                "impacted_symbols": [],
                "impacted_files": [],
                "tests_to_run": [],
                "test_coverage_status": "no_tests_found",
            }

        file_obj = self.db.query(File).filter_by(id=symbol.file_id).first()
        visited_sym_ids: set[str] = {str(symbol.id)}
        impacted_symbols: list[dict[str, Any]] = []
        impacted_files: set[str] = {file_obj.path} if file_obj else set()
        queue: list[tuple[str, int]] = [(str(symbol.id), 0)]

        while queue:
            curr_id, depth = queue.pop(0)
            if depth >= max_depth:
                continue

            # Incoming callers (who breaks if curr_id changes)
            caller_edges = (
                self.db.query(Relationship)
                .filter_by(
                    repository_id=repository_id,
                    target_type="symbol",
                    target_id=curr_id,
                    relationship_type=RelationshipType.CALLS,
                )
                .all()
            )
            for ce in caller_edges:
                if ce.source_id not in visited_sym_ids:
                    visited_sym_ids.add(ce.source_id)
                    s_obj = self.db.query(Symbol).filter_by(id=UUID(ce.source_id)).first()
                    if s_obj:
                        s_file = self.db.query(File).filter_by(id=s_obj.file_id).first()
                        f_path = s_file.path if s_file else ""
                        if f_path:
                            impacted_files.add(f_path)
                        impacted_symbols.append({
                            "id": str(s_obj.id),
                            "name": s_obj.name,
                            "file": f_path,
                            "line": s_obj.start_line,
                            "relationship": "caller",
                            "depth": depth + 1,
                        })
                        queue.append((str(s_obj.id), depth + 1))

        # Check tests covering these files or symbols
        tests_to_run: list[str] = []
        for fp in impacted_files:
            test_files = self.db.query(File).filter(File.repository_id == repository_id, File.path.ilike("%test%")).all()
            for tf in test_files:
                base = tf.path.split("/")[-1].replace("test_", "").replace(".test.", ".").replace(".spec.", ".")
                if base.split(".")[0] in fp:
                    if tf.path not in tests_to_run:
                        tests_to_run.append(tf.path)

        risk = "low"
        if len(impacted_symbols) > 5 or (impacted_symbols and not tests_to_run):
            risk = "high"
        elif len(impacted_symbols) >= 2:
            risk = "medium"

        return {
            "symbol": {
                "id": str(symbol.id),
                "name": symbol.name,
                "file": file_obj.path if file_obj else "",
                "signature": symbol.signature,
            },
            "risk_level": risk,
            "impacted_symbols_count": len(impacted_symbols),
            "impacted_files_count": len(impacted_files),
            "impacted_symbols": impacted_symbols,
            "impacted_files": list(impacted_files),
            "tests_to_run": tests_to_run,
            "test_coverage_status": "covered" if tests_to_run else "no_tests_found",
        }

    def build_symbol_timeline(self, repository_id: UUID, symbol_id: UUID) -> list[dict[str, Any]]:
        """
        Builds chronological history timeline for a symbol:
        introduced -> modified -> bug fix -> refactor -> test change
        """
        repo = self.db.query(Repository).filter_by(id=repository_id).first()
        symbol = self.db.query(Symbol).filter_by(id=symbol_id).first()
        if not symbol:
            return []

        rels = (
            self.db.query(Relationship)
            .filter_by(
                repository_id=repository_id,
                source_type="symbol",
                source_id=str(symbol.id),
            )
            .all()
        )

        timeline = []
        for r in rels:
            commit = self.db.query(Commit).filter_by(sha=r.target_id).first()
            if not commit:
                continue

            # Classify event
            msg_lower = commit.message.lower()
            event_type = "modified"
            if r.relationship_type == RelationshipType.INTRODUCED_BY:
                event_type = "introduced"
            elif any(w in msg_lower for w in ("fix", "bug", "issue", "patch")):
                event_type = "bug_fix"
            elif any(w in msg_lower for w in ("refactor", "cleanup", "clean")):
                event_type = "refactor"
            elif "test" in msg_lower:
                event_type = "test_change"

            # Find linked PR and Issue
            linked_pr = None
            linked_issue = None
            if commit.pull_request_id:
                pr = self.db.query(PullRequest).filter_by(id=commit.pull_request_id).first()
                if pr:
                    linked_pr = {
                        "number": pr.number,
                        "title": pr.title,
                        "url": f"{repo.url}/pull/{pr.number}" if repo else "",
                    }
                    # Check linked issue
                    pr_issue_rel = (
                        self.db.query(Relationship)
                        .filter_by(
                            repository_id=repository_id,
                            source_type="pull_request",
                            source_id=str(pr.id),
                        )
                        .first()
                    )
                    if pr_issue_rel:
                        issue = self.db.query(Issue).filter_by(id=UUID(pr_issue_rel.target_id)).first()
                        if issue:
                            linked_issue = {
                                "number": issue.number,
                                "title": issue.title,
                                "url": f"{repo.url}/issues/{issue.number}" if repo else "",
                            }

            c_url = f"{repo.url}/commit/{commit.sha}" if repo else ""
            timeline.append({
                "event_type": event_type,
                "relationship": r.relationship_type.value,
                "commit_sha": commit.sha,
                "author": commit.author_name,
                "date": commit.committed_at.isoformat(),
                "message": commit.message,
                "url": c_url,
                "pull_request": linked_pr,
                "issue": linked_issue,
            })

        # Sort chronologically
        timeline.sort(key=lambda x: x["date"])
        return timeline

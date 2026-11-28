import logging
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.all_models import (
    Branch,
    Commit,
    CommitFile,
    Contributor,
    ContributorJourney,
    File,
    Issue,
    IssueComment,
    JobStatus,
    PullRequest,
    PullRequestFile,
    PullRequestReview,
    Repository,
    RepositoryAnalysisJob,
    RepositoryStatus,
    Symbol,
)
from app.services.github.client import GitHubClient
from app.services.github.exceptions import (
    GitHubNotFoundError,
    GitHubRateLimitError,
)

logger = logging.getLogger(__name__)


def detect_language(path: str) -> str | None:
    """Infer programming language from file extension."""
    ext = path.split(".")[-1].lower() if "." in path else ""
    mapping = {
        "py": "Python",
        "js": "JavaScript",
        "jsx": "JavaScript",
        "ts": "TypeScript",
        "tsx": "TypeScript",
        "java": "Java",
        "go": "Go",
        "rs": "Rust",
        "cpp": "C++",
        "c": "C",
        "h": "C",
        "hpp": "C++",
        "rb": "Ruby",
        "php": "PHP",
        "cs": "C#",
        "html": "HTML",
        "css": "CSS",
        "sql": "SQL",
        "md": "Markdown",
        "json": "JSON",
        "yml": "YAML",
        "yaml": "YAML",
    }
    return mapping.get(ext)


class IngestionPipeline:
    """
    Orchestrates ingestion of a GitHub repository into PostgreSQL:
    Repository Metadata -> Branches -> Files -> Commits & Diffs -> Issues -> PRs & Reviews -> Contributors.
    """

    def __init__(self, db: Session, client: GitHubClient | None = None):
        self.db = db
        self.client = client or GitHubClient()

    def update_job(
        self,
        job: RepositoryAnalysisJob,
        status: JobStatus,
        progress_pct: int,
        step: str,
        error: str | None = None,
    ):
        job.status = status
        job.progress_pct = progress_pct
        job.current_step = step
        if error:
            job.error_message = error
        if status == JobStatus.RUNNING and not job.started_at:
            job.started_at = datetime.now(UTC)
        elif status in (JobStatus.COMPLETED, JobStatus.FAILED):
            job.completed_at = datetime.now(UTC)
        self.db.commit()

    async def run(self, repository_id: UUID, job_id: UUID):
        repo = self.db.query(Repository).filter_by(id=repository_id).first()
        job = self.db.query(RepositoryAnalysisJob).filter_by(id=job_id).first()

        if not repo or not job:
            logger.error(f"Missing repository {repository_id} or job {job_id}")
            return

        try:
            self.update_job(job, JobStatus.RUNNING, 5, "Connecting to GitHub repository")
            repo.status = RepositoryStatus.INDEXING
            self.db.commit()

            # ------------------------------------------------------------------
            # 1. METADATA & REPO DETAILS
            # ------------------------------------------------------------------
            meta = await self.client.get_repository_metadata(repo.owner, repo.name)
            repo.description = meta.get("description")
            repo.default_branch = meta.get("default_branch") or "main"
            self.db.commit()

            self.update_job(job, JobStatus.RUNNING, 10, "Repository connected")

            # ------------------------------------------------------------------
            # 2. BRANCHES
            # ------------------------------------------------------------------
            try:
                branches_data = await self.client.get_branches(repo.owner, repo.name)
                for b_data in branches_data:
                    b_name = b_data.get("name")
                    commit_sha = b_data.get("commit", {}).get("sha")
                    existing_b = self.db.query(Branch).filter_by(repository_id=repo.id, name=b_name).first()
                    if not existing_b:
                        new_b = Branch(
                            repository_id=repo.id,
                            name=b_name,
                            commit_sha=commit_sha,
                            is_default=(b_name == repo.default_branch),
                        )
                        self.db.add(new_b)
                self.db.commit()
            except Exception as e:
                logger.warning(f"Failed to fetch branches: {e}")

            # ------------------------------------------------------------------
            # 3. REPOSITORY TREE & FILES
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 20, "Fetching file tree")
            file_map: dict[str, File] = {}
            code_files_to_parse: list[tuple[str, File]] = []
            try:
                tree_items = await self.client.get_tree(repo.owner, repo.name, tree_sha=repo.default_branch)
                files_count = 0
                for item in tree_items:
                    if item.get("type") == "blob":  # file, not tree/directory
                        path = item.get("path")
                        size = item.get("size", 0)
                        existing_file = self.db.query(File).filter_by(repository_id=repo.id, path=path).first()
                        if not existing_file:
                            new_file = File(
                                repository_id=repo.id,
                                path=path,
                                language=detect_language(path),
                                size_bytes=size,
                            )
                            self.db.add(new_file)
                            self.db.flush()
                            file_map[path] = new_file
                            if new_file.language and not any(x in path.lower() for x in ("min.", "lock", "package-lock", "dist/", "build/")):
                                code_files_to_parse.append((path, new_file))
                        else:
                            file_map[path] = existing_file
                            if existing_file.language and not any(x in path.lower() for x in ("min.", "lock", "package-lock", "dist/", "build/")):
                                code_files_to_parse.append((path, existing_file))
                        files_count += 1
                self.db.commit()

                # Parse symbols with Tree-sitter for top source code files
                from app.services.parser import parse_code_content
                symbols_extracted = 0
                for path, file_record in code_files_to_parse[:35]:
                    try:
                        content = await self.client.get_file_content(repo.owner, repo.name, path, ref=repo.default_branch)
                        if content:
                            parse_res = parse_code_content(content, file_record.language)
                            for s in parse_res.symbols:
                                existing_sym = self.db.query(Symbol).filter_by(file_id=file_record.id, name=s.name).first()
                                if not existing_sym:
                                    sym_obj = Symbol(
                                        file_id=file_record.id,
                                        name=s.name,
                                        symbol_type=s.symbol_type,
                                        start_line=s.start_line,
                                        end_line=s.end_line,
                                        signature=s.signature,
                                        docstring=s.docstring,
                                        code_content=s.code_content,
                                    )
                                    self.db.add(sym_obj)
                                    symbols_extracted += 1
                            self.db.commit()
                    except Exception as parse_err:
                        logger.debug(f"Could not parse symbols for {path}: {parse_err}")

                self.update_job(job, JobStatus.RUNNING, 35, f"Files {files_count}/{files_count}, Symbols {symbols_extracted}")
            except Exception as e:
                logger.warning(f"Failed to fetch repository tree: {e}")

            # ------------------------------------------------------------------
            # 4. COMMITS & DIFFS
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 40, "Fetching commits and diffs")
            commits_processed = 0
            try:
                commits_data = await self.client.get_commits(repo.owner, repo.name, limit=50)
                for c_item in commits_data:
                    sha = c_item.get("sha")
                    commit_obj = c_item.get("commit", {})
                    author_obj = commit_obj.get("author", {})
                    author_name = author_obj.get("name") or "Unknown"
                    author_email = author_obj.get("email") or "unknown@example.com"
                    commit_msg = commit_obj.get("message") or ""

                    # Parse commit date
                    committed_at_str = author_obj.get("date")
                    committed_at = datetime.now(UTC)
                    if committed_at_str:
                        try:
                            committed_at = datetime.fromisoformat(committed_at_str.replace("Z", "+00:00"))
                        except Exception:
                            pass

                    # Contributor
                    gh_author = c_item.get("author")
                    contrib_id = None
                    if gh_author and gh_author.get("login"):
                        username = gh_author["login"]
                        contrib = self.db.query(Contributor).filter_by(username=username).first()
                        if not contrib:
                            contrib = Contributor(
                                username=username,
                                avatar_url=gh_author.get("avatar_url"),
                                first_seen_at=committed_at,
                            )
                            self.db.add(contrib)
                            self.db.flush()
                        contrib_id = contrib.id

                    existing_commit = self.db.query(Commit).filter_by(sha=sha).first()
                    if not existing_commit:
                        existing_commit = Commit(
                            sha=sha,
                            repository_id=repo.id,
                            contributor_id=contrib_id,
                            author_name=author_name,
                            author_email=author_email,
                            committed_at=committed_at,
                            message=commit_msg,
                        )
                        self.db.add(existing_commit)
                        self.db.flush()

                        # Ingest commit files & patch diffs for first 15 commits to respect rate limits
                        if commits_processed < 15:
                            try:
                                detail = await self.client.get_commit_detail(repo.owner, repo.name, sha)
                                for f in detail.get("files", []):
                                    fname = f.get("filename")
                                    cf = CommitFile(
                                        commit_sha=sha,
                                        filename=fname,
                                        status=f.get("status", "modified"),
                                        additions=f.get("additions", 0),
                                        deletions=f.get("deletions", 0),
                                        patch=f.get("patch"),
                                        file_id=file_map.get(fname).id if fname in file_map else None,
                                    )
                                    self.db.add(cf)
                            except Exception as diff_err:
                                logger.warning(f"Could not fetch diff for commit {sha}: {diff_err}")

                    commits_processed += 1
                self.db.commit()
                self.update_job(job, JobStatus.RUNNING, 55, f"Commits {commits_processed}/{commits_processed}")
            except Exception as e:
                logger.warning(f"Failed to fetch commits: {e}")

            # ------------------------------------------------------------------
            # 5. ISSUES & COMMENTS
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 60, "Fetching issues")
            issues_processed = 0
            try:
                issues_data = await self.client.get_issues(repo.owner, repo.name, limit=500)
                for i_item in issues_data:
                    num = i_item.get("number")
                    title = i_item.get("title", "")
                    body = i_item.get("body")
                    state = i_item.get("state", "open")
                    labels = [lbl.get("name") for lbl in i_item.get("labels", []) if isinstance(lbl, dict)]

                    created_at_str = i_item.get("created_at")
                    created_at = datetime.now(UTC)
                    if created_at_str:
                        try:
                            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                        except Exception:
                            pass

                    existing_issue = self.db.query(Issue).filter_by(repository_id=repo.id, number=num).first()
                    if not existing_issue:
                        existing_issue = Issue(
                            repository_id=repo.id,
                            number=num,
                            title=title,
                            body=body,
                            state=state,
                            labels=labels,
                            created_at=created_at,
                        )
                        self.db.add(existing_issue)
                        self.db.flush()

                        # Ingest top 3 issue comments for top 10 issues
                        if i_item.get("comments", 0) > 0 and issues_processed < 10:
                            try:
                                comments = await self.client.get_issue_comments(repo.owner, repo.name, num, limit=5)
                                for c in comments:
                                    c_author = c.get("user", {}).get("login", "Unknown")
                                    c_body = c.get("body", "")
                                    ic = IssueComment(
                                        issue_id=existing_issue.id,
                                        author_name=c_author,
                                        body=c_body,
                                    )
                                    self.db.add(ic)
                            except Exception:
                                pass

                    issues_processed += 1
                self.db.commit()
                self.update_job(job, JobStatus.RUNNING, 75, f"Issues {issues_processed}/{issues_processed}")
            except Exception as e:
                logger.warning(f"Failed to fetch issues: {e}")

            # ------------------------------------------------------------------
            # 6. PULL REQUESTS, FILES & REVIEWS
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 80, "Fetching pull requests & reviews")
            prs_processed = 0
            reviews_processed = 0
            try:
                prs_data = await self.client.get_pull_requests(repo.owner, repo.name, limit=500)
                for pr_item in prs_data:
                    pr_num = pr_item.get("number")
                    pr_title = pr_item.get("title", "")
                    pr_body = pr_item.get("body")
                    pr_state = pr_item.get("state", "open")
                    is_merged = pr_item.get("merged_at") is not None

                    created_at_str = pr_item.get("created_at")
                    created_at = datetime.now(UTC)
                    if created_at_str:
                        try:
                            created_at = datetime.fromisoformat(created_at_str.replace("Z", "+00:00"))
                        except Exception:
                            pass

                    # Contributor
                    gh_user = pr_item.get("user")
                    contrib_id = None
                    if gh_user and gh_user.get("login"):
                        username = gh_user["login"]
                        contrib = self.db.query(Contributor).filter_by(username=username).first()
                        if not contrib:
                            contrib = Contributor(
                                username=username,
                                avatar_url=gh_user.get("avatar_url"),
                                first_seen_at=created_at,
                            )
                            self.db.add(contrib)
                            self.db.flush()
                        contrib_id = contrib.id

                    existing_pr = self.db.query(PullRequest).filter_by(repository_id=repo.id, number=pr_num).first()
                    if not existing_pr:
                        existing_pr = PullRequest(
                            repository_id=repo.id,
                            number=pr_num,
                            title=pr_title,
                            body=pr_body,
                            state=pr_state,
                            is_merged=is_merged,
                            author_id=contrib_id,
                            created_at=created_at,
                        )
                        self.db.add(existing_pr)
                        self.db.flush()

                        # Ingest PR files & reviews for top 10 PRs
                        if prs_processed < 10:
                            try:
                                pr_files = await self.client.get_pull_request_files(repo.owner, repo.name, pr_num)
                                for pf in pr_files:
                                    prf = PullRequestFile(
                                        pull_request_id=existing_pr.id,
                                        filename=pf.get("filename"),
                                        status=pf.get("status", "modified"),
                                        additions=pf.get("additions", 0),
                                        deletions=pf.get("deletions", 0),
                                        patch=pf.get("patch"),
                                    )
                                    self.db.add(prf)

                                reviews = await self.client.get_pull_request_reviews(repo.owner, repo.name, pr_num)
                                for rev in reviews:
                                    rev_author = rev.get("user", {}).get("login", "Reviewer")
                                    prev_rev = PullRequestReview(
                                        pull_request_id=existing_pr.id,
                                        reviewer_name=rev_author,
                                        state=rev.get("state", "COMMENTED"),
                                        body=rev.get("body"),
                                    )
                                    self.db.add(prev_rev)
                                    reviews_processed += 1
                            except Exception as pr_detail_err:
                                logger.warning(f"Could not fetch reviews/files for PR #{pr_num}: {pr_detail_err}")

                    prs_processed += 1
                self.db.commit()
                self.update_job(
                    job,
                    JobStatus.RUNNING,
                    90,
                    f"PRs {prs_processed}/{prs_processed}, Reviews {reviews_processed}",
                )
            except Exception as e:
                logger.warning(f"Failed to fetch pull requests: {e}")

            # ------------------------------------------------------------------
            # 7. CONTRIBUTORS & JOURNEY AGGREGATIONS
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 95, "Linking contributor journeys")
            try:
                contributors = self.db.query(Contributor).all()
                for c in contributors:
                    existing_j = self.db.query(ContributorJourney).filter_by(
                        contributor_id=c.id, repository_id=repo.id
                    ).first()
                    if not existing_j:
                        total_prs = self.db.query(PullRequest).filter_by(author_id=c.id, repository_id=repo.id).count()
                        merged_prs = self.db.query(PullRequest).filter_by(
                            author_id=c.id, repository_id=repo.id, is_merged=True
                        ).count()
                        j = ContributorJourney(
                            contributor_id=c.id,
                            repository_id=repo.id,
                            total_prs=total_prs,
                            total_merged=merged_prs,
                        )
                        self.db.add(j)
                self.db.commit()
            except Exception as e:
                logger.warning(f"Failed to link contributors: {e}")

            # ------------------------------------------------------------------
            # 8. KNOWLEDGE GRAPH & CODE RELATIONSHIP LINKING
            # ------------------------------------------------------------------
            self.update_job(job, JobStatus.RUNNING, 98, "Building provenance relationships")
            try:
                from app.services.knowledge.linker import KnowledgeLinker
                linker = KnowledgeLinker(self.db)
                rels_created = linker.link_repository(repo.id)
                calls_linked = linker.link_symbol_calls(repo.id)
                logger.info(
                    f"Created {rels_created} provenance relationships and {calls_linked} call edges "
                    f"for {repo.owner}/{repo.name}"
                )
            except Exception as e:
                logger.warning(f"Failed to build provenance relationships: {e}")

            # ------------------------------------------------------------------
            # SUCCESS COMPLETION
            # ------------------------------------------------------------------
            repo.status = RepositoryStatus.READY
            repo.last_indexed_at = datetime.now(UTC)
            self.update_job(job, JobStatus.COMPLETED, 100, "Repository ready.")
            self.db.commit()
            logger.info(f"Ingestion complete for repository {repo.owner}/{repo.name}")

        except GitHubRateLimitError as rle:
            logger.error(f"GitHub Rate Limit hit during ingestion: {rle}")
            repo.status = RepositoryStatus.FAILED
            self.update_job(
                job,
                JobStatus.FAILED,
                job.progress_pct,
                "GitHub rate limit reached.",
                error=f"Rate limit reached. Retry after {rle.retry_after or 60} seconds.",
            )
            self.db.commit()

        except GitHubNotFoundError as nfe:
            logger.error(f"Repository not found on GitHub: {nfe}")
            repo.status = RepositoryStatus.FAILED
            self.update_job(
                job,
                JobStatus.FAILED,
                job.progress_pct,
                "Repository not found on GitHub.",
                error=str(nfe),
            )
            self.db.commit()

        except Exception as e:
            logger.error(f"Ingestion pipeline failed: {e}", exc_info=True)
            repo.status = RepositoryStatus.FAILED
            self.update_job(
                job,
                JobStatus.FAILED,
                job.progress_pct,
                "Ingestion failed.",
                error=str(e),
            )
            self.db.commit()

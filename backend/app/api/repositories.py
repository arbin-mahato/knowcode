import re
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import joinedload, selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.models.all_models import (
    Commit,
    CommitFile,
    Contributor,
    ContributorJourney,
    File,
    Issue,
    JobStatus,
    JobType,
    PullRequest,
    PullRequestFile,
    PullRequestReview,
    Repository,
    RepositoryAnalysisJob,
    RepositoryStatus,
    Symbol,
)
from app.queue.redis import indexing_queue
from app.services.github.client import GitHubClient
from app.schemas.repository import (
    CommitRead,
    FileRead,
    IssueRead,
    JobSummary,
    PaginatedResponse,
    PullRequestRead,
    RepositoryCreate,
    RepositoryRead,
    RepositoryStatusRead,
    SymbolRead,
)

router = APIRouter(prefix="/repositories", tags=["Repositories"])


def parse_github_url(url: str) -> tuple[str, str]:
    """Extract owner and repo from valid GitHub URL."""
    clean_url = url.strip().rstrip("/")
    if clean_url.endswith(".git"):
        clean_url = clean_url[:-4]
    match = re.match(r"^https?://(?:www\.)?github\.com/([^/]+)/([^/]+)$", clean_url)
    if not match:
        raise ValueError("Invalid GitHub URL format")
    owner, repo = match.groups()
    return owner, repo


async def run_ingestion_background(job_id: str, repository_id: str):
    """Executes ingestion in background for FastAPI background_tasks."""
    from sqlalchemy.orm import Session
    from app.jobs.tasks import sync_engine
    from app.services.ingestion import IngestionPipeline
    with Session(sync_engine) as session:
        pipeline = IngestionPipeline(db=session)
        await pipeline.run(UUID(repository_id), UUID(job_id))


@router.get("", response_model=PaginatedResponse)
async def list_repositories(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """List all registered repositories with their latest statuses."""
    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count(Repository.id))) or 0
    stmt = (
        select(Repository)
        .order_by(desc(Repository.updated_at))
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    repos = result.scalars().all()
    items = [RepositoryRead.model_validate(r).model_dump() for r in repos]
    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )


@router.post("", response_model=RepositoryRead, status_code=status.HTTP_201_CREATED)
async def create_or_get_repository(
    payload: RepositoryCreate,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Register a GitHub repository for analysis and trigger the initial ingestion job.
    """
    try:
        owner, name = parse_github_url(payload.url)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    normalized_url = f"https://github.com/{owner}/{name}"

    # Check if already registered
    stmt = select(Repository).where(
        (Repository.url == normalized_url) | (Repository.url == payload.url)
    )
    result = await db.execute(stmt)
    repo = result.scalars().first()

    if not repo:
        repo = Repository(
            url=normalized_url,
            owner=owner,
            name=name,
            status=RepositoryStatus.QUEUED,
        )
        db.add(repo)
        await db.flush()

        # Create initial Analysis Job
        job = RepositoryAnalysisJob(
            repository_id=repo.id,
            job_type=JobType.INGESTION,
            status=JobStatus.QUEUED,
            progress_pct=0,
            current_step="Queued for ingestion",
        )
        db.add(job)
        await db.commit()
        await db.refresh(repo)

        # Enqueue in Redis Queue
        try:
            indexing_queue.enqueue(
                "app.jobs.tasks.job_repository_ingestion",
                str(job.id),
                str(repo.id),
            )
        except Exception:
            pass

        # Execute reliably in FastAPI background tasks
        background_tasks.add_task(run_ingestion_background, str(job.id), str(repo.id))
    elif repo.status in (RepositoryStatus.NOT_INDEXED, RepositoryStatus.QUEUED, RepositoryStatus.FAILED):
        job = RepositoryAnalysisJob(
            repository_id=repo.id,
            job_type=JobType.INGESTION,
            status=JobStatus.QUEUED,
            progress_pct=0,
            current_step="Queued for ingestion",
        )
        db.add(job)
        repo.status = RepositoryStatus.QUEUED
        await db.commit()
        await db.refresh(repo)

        try:
            indexing_queue.enqueue(
                "app.jobs.tasks.job_repository_ingestion",
                str(job.id),
                str(repo.id),
            )
        except Exception:
            pass

        background_tasks.add_task(run_ingestion_background, str(job.id), str(repo.id))

    return repo


@router.post("/{id}/analyze", response_model=JobSummary, status_code=status.HTTP_202_ACCEPTED)
async def trigger_repository_analysis(
    id: UUID,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """
    Manually trigger or restart ingestion for an existing repository.
    """
    stmt = select(Repository).where(Repository.id == id)
    result = await db.execute(stmt)
    repo = result.scalars().first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    repo.status = RepositoryStatus.QUEUED
    job = RepositoryAnalysisJob(
        repository_id=repo.id,
        job_type=JobType.INGESTION,
        status=JobStatus.QUEUED,
        progress_pct=0,
        current_step="Queued for ingestion",
    )
    db.add(job)
    await db.commit()
    await db.refresh(job)

    try:
        indexing_queue.enqueue(
            "app.jobs.tasks.job_repository_ingestion",
            str(job.id),
            str(repo.id),
        )
    except Exception:
        pass

    background_tasks.add_task(run_ingestion_background, str(job.id), str(repo.id))
    return job


@router.get("/{id}", response_model=RepositoryRead)
async def get_repository(id: UUID, db: AsyncSession = Depends(get_db)):
    """Retrieve repository by UUID."""
    stmt = select(Repository).where(Repository.id == id)
    result = await db.execute(stmt)
    repo = result.scalars().first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")
    return repo


@router.get("/{id}/status", response_model=RepositoryStatusRead)
async def get_repository_status(id: UUID, db: AsyncSession = Depends(get_db)):
    """Retrieve repository status, counts, and active analysis job."""
    stmt = select(Repository).where(Repository.id == id)
    result = await db.execute(stmt)
    repo = result.scalars().first()
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    # Fetch latest active or completed job
    job_stmt = (
        select(RepositoryAnalysisJob)
        .where(RepositoryAnalysisJob.repository_id == id)
        .order_by(desc(RepositoryAnalysisJob.created_at))
        .limit(1)
    )
    job_result = await db.execute(job_stmt)
    latest_job = job_result.scalars().first()

    # Aggregate counts
    files_count = await db.scalar(select(func.count(File.id)).where(File.repository_id == id)) or 0
    symbols_count = await db.scalar(
        select(func.count(Symbol.id))
        .join(File, Symbol.file_id == File.id)
        .where(File.repository_id == id)
    ) or 0
    commits_count = await db.scalar(select(func.count(Commit.sha)).where(Commit.repository_id == id)) or 0
    issues_count = await db.scalar(select(func.count(Issue.id)).where(Issue.repository_id == id)) or 0
    open_issues_count = await db.scalar(select(func.count(Issue.id)).where(Issue.repository_id == id, Issue.state == "open")) or 0
    closed_issues_count = await db.scalar(select(func.count(Issue.id)).where(Issue.repository_id == id, Issue.state == "closed")) or 0

    pulls_count = await db.scalar(select(func.count(PullRequest.id)).where(PullRequest.repository_id == id)) or 0
    open_pulls_count = await db.scalar(select(func.count(PullRequest.id)).where(PullRequest.repository_id == id, PullRequest.state == "open", PullRequest.is_merged == False)) or 0
    merged_pulls_count = await db.scalar(select(func.count(PullRequest.id)).where(PullRequest.repository_id == id, or_(PullRequest.is_merged == True, PullRequest.state == "closed"))) or 0

    reviews_count = await db.scalar(
        select(func.count(PullRequestReview.id))
        .join(PullRequest, PullRequestReview.pull_request_id == PullRequest.id)
        .where(PullRequest.repository_id == id)
    ) or 0
    try:
        journeys_count = await db.scalar(
            select(func.count(ContributorJourney.id)).where(ContributorJourney.repository_id == id)
        ) or 0
    except Exception:
        journeys_count = 0

    try:
        commit_authors_count = await db.scalar(
            select(func.count(func.distinct(Commit.author_name))).where(Commit.repository_id == id)
        ) or 0
    except Exception:
        commit_authors_count = 0
    contributors_count = max(journeys_count, commit_authors_count, 1 if commits_count > 0 else 0)

    rate_limit_msg = None
    if latest_job and latest_job.error_message and "rate limit" in latest_job.error_message.lower():
        rate_limit_msg = latest_job.error_message

    return RepositoryStatusRead(
        repository_id=repo.id,
        status=repo.status,
        last_indexed_at=repo.last_indexed_at,
        active_job=JobSummary.model_validate(latest_job) if latest_job else None,
        files_count=files_count,
        symbols_count=symbols_count,
        commits_count=commits_count,
        issues_count=issues_count,
        open_issues_count=open_issues_count,
        closed_issues_count=closed_issues_count,
        pull_requests_count=pulls_count,
        open_pull_requests_count=open_pulls_count,
        merged_pull_requests_count=merged_pulls_count,
        reviews_count=reviews_count,
        contributors_count=contributors_count,
        rate_limit_warning=rate_limit_msg,
    )


@router.get("/{id}/files", response_model=PaginatedResponse)
async def list_repository_files(
    id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List repository files with pagination."""
    # Verify repo exists
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count(File.id)).where(File.repository_id == id)) or 0

    stmt = (
        select(File)
        .where(File.repository_id == id)
        .order_by(File.path)
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    files = result.scalars().all()

    return PaginatedResponse(
        items=[FileRead.model_validate(f).model_dump() for f in files],
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )


@router.get("/{id}/files/{path:path}")
async def get_repository_file(id: UUID, path: str, db: AsyncSession = Depends(get_db)):
    """Return persisted file metadata and source from the indexed repository branch."""
    repo = await db.scalar(select(Repository).where(Repository.id == id))
    file = await db.scalar(select(File).where(File.repository_id == id, File.path == path))
    if not repo or not file:
        raise HTTPException(status_code=404, detail="File not found")
    from app.services.github.client import GitHubClient
    content = await GitHubClient().get_file_content(repo.owner, repo.name, path, ref=repo.default_branch)
    return {**FileRead.model_validate(file).model_dump(), "content": content}


@router.get("/{id}/commits", response_model=PaginatedResponse)
async def list_repository_commits(
    id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List repository commits with pagination."""
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count(Commit.sha)).where(Commit.repository_id == id)) or 0

    stmt = (
        select(Commit)
        .where(Commit.repository_id == id)
        .order_by(desc(Commit.committed_at))
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    commits = result.scalars().all()

    return PaginatedResponse(
        items=[CommitRead.model_validate(c).model_dump() for c in commits],
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )


@router.get("/{id}/commits/{sha}")
async def get_repository_commit(id: UUID, sha: str, db: AsyncSession = Depends(get_db)):
    commit = await db.scalar(select(Commit).where(Commit.repository_id == id, Commit.sha == sha))
    if not commit:
        raise HTTPException(status_code=404, detail="Commit not found")
    files = (await db.execute(select(CommitFile).where(CommitFile.commit_sha == sha))).scalars().all()
    return {**CommitRead.model_validate(commit).model_dump(), "files": [{"filename": f.filename, "status": f.status, "additions": f.additions, "deletions": f.deletions, "patch": f.patch} for f in files]}


@router.get("/{id}/issues", response_model=PaginatedResponse)
async def list_repository_issues(
    id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """List repository issues with pagination."""
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count(Issue.id)).where(Issue.repository_id == id)) or 0

    stmt = (
        select(Issue)
        .where(Issue.repository_id == id)
        .order_by(desc(Issue.number))
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    issues = result.scalars().all()

    return PaginatedResponse(
        items=[IssueRead.model_validate(i).model_dump() for i in issues],
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )


@router.get("/{id}/pulls", response_model=PaginatedResponse)
async def list_repository_pulls(
    id: UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=1000),
    db: AsyncSession = Depends(get_db),
):
    """List repository pull requests with pagination."""
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    offset = (page - 1) * page_size
    total = await db.scalar(select(func.count(PullRequest.id)).where(PullRequest.repository_id == id)) or 0

    stmt = (
        select(PullRequest)
        .where(PullRequest.repository_id == id)
        .order_by(desc(PullRequest.number))
        .offset(offset)
        .limit(page_size)
    )
    result = await db.execute(stmt)
    prs = result.scalars().all()

    author_ids = [p.author_id for p in prs if p.author_id]
    author_map = {}
    if author_ids:
        try:
            contrib_rows = (await db.execute(select(Contributor.id, Contributor.username).where(Contributor.id.in_(author_ids)))).all()
            author_map = {row[0]: row[1] for row in contrib_rows}
        except Exception:
            pass

    items = []
    for p in prs:
        items.append({
            "id": str(p.id),
            "repository_id": str(p.repository_id),
            "number": p.number,
            "title": p.title,
            "body": p.body,
            "state": p.state,
            "is_merged": p.is_merged,
            "author_name": author_map.get(p.author_id, "Contributor"),
            "merged_at": p.merged_at.isoformat() if p.merged_at else None,
            "created_at": p.created_at.isoformat() if p.created_at else None,
        })

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )


@router.get("/{id}/pulls/{number}")
async def get_repository_pull(id: UUID, number: int, db: AsyncSession = Depends(get_db)):
    """Retrieve detailed pull request with changed files and diff patches."""
    repo = await db.scalar(select(Repository).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    pr = await db.scalar(select(PullRequest).where(PullRequest.repository_id == id, PullRequest.number == number))
    if not pr:
        raise HTTPException(status_code=404, detail="Pull request not found")

    # Fetch pull request files from DB
    files_data = []
    try:
        pr_files = (await db.execute(select(PullRequestFile).where(PullRequestFile.pull_request_id == pr.id))).scalars().all()
        if pr_files:
            files_data = [
                {
                    "filename": f.filename,
                    "status": f.status,
                    "additions": f.additions,
                    "deletions": f.deletions,
                    "patch": f.patch,
                }
                for f in pr_files
            ]
    except Exception:
        pr_files = []

    # If no files in DB, dynamically fetch from GitHub API and cache
    if not files_data:
        try:
            client = GitHubClient()
            gh_files = await client.get_pull_request_files(repo.owner, repo.name, number)
            for gf in gh_files:
                filename = gf.get("filename", "")
                status_str = gf.get("status", "modified")
                additions = gf.get("additions", 0)
                deletions = gf.get("deletions", 0)
                patch = gf.get("patch", "")
                files_data.append({
                    "filename": filename,
                    "status": status_str,
                    "additions": additions,
                    "deletions": deletions,
                    "patch": patch,
                })
                try:
                    new_prf = PullRequestFile(
                        pull_request_id=pr.id,
                        filename=filename,
                        status=status_str,
                        additions=additions,
                        deletions=deletions,
                        patch=patch,
                    )
                    db.add(new_prf)
                except Exception:
                    pass
            try:
                await db.commit()
            except Exception:
                pass
        except Exception:
            pass

    author_name = "Contributor"
    if pr.author_id:
        try:
            contrib = await db.scalar(select(Contributor).where(Contributor.id == pr.author_id))
            if contrib:
                author_name = contrib.username
        except Exception:
            pass

    return {
        "id": str(pr.id),
        "repository_id": str(pr.repository_id),
        "number": pr.number,
        "title": pr.title,
        "body": pr.body,
        "state": pr.state,
        "is_merged": pr.is_merged,
        "author_name": author_name,
        "merged_at": pr.merged_at.isoformat() if pr.merged_at else None,
        "created_at": pr.created_at.isoformat() if pr.created_at else None,
        "files": files_data,
    }


@router.get("/{id}/symbols", response_model=PaginatedResponse)
async def list_repository_symbols(
    id: UUID,
    symbol_type: str | None = Query(None),
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    """List extracted code symbols for repository."""
    repo = await db.scalar(select(Repository.id).where(Repository.id == id))
    if not repo:
        raise HTTPException(status_code=404, detail="Repository not found")

    offset = (page - 1) * page_size
    query = (
        select(Symbol, File.path.label("file_path"))
        .join(File, Symbol.file_id == File.id)
        .where(File.repository_id == id)
    )
    if symbol_type:
        query = query.where(Symbol.symbol_type.ilike(symbol_type))
    if q:
        query = query.where(Symbol.name.ilike(f"%{q}%"))

    total_query = select(func.count(Symbol.id)).join(File, Symbol.file_id == File.id).where(File.repository_id == id)
    if symbol_type:
        total_query = total_query.where(Symbol.symbol_type.ilike(symbol_type))
    if q:
        total_query = total_query.where(Symbol.name.ilike(f"%{q}%"))

    total = await db.scalar(total_query) or 0

    stmt = query.order_by(Symbol.name).offset(offset).limit(page_size)
    result = await db.execute(stmt)
    rows = result.all()

    items = []
    for sym, file_path in rows:
        data = SymbolRead.model_validate(sym).model_dump()
        data["file_path"] = file_path
        items.append(data)

    return PaginatedResponse(
        items=items,
        total=total,
        page=page,
        page_size=page_size,
        has_next=(offset + page_size) < total,
    )

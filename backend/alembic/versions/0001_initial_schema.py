"""initial_schema

Revision ID: 0001_initial_schema
Revises: 
Create Date: 2026-09-21 19:35:00.000000

"""
import sqlalchemy as sa
from pgvector.sqlalchemy import Vector
from sqlalchemy.dialects import postgresql

from alembic import op

# revision identifiers, used by Alembic.
revision = '0001_initial_schema'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Ensure pgvector extension
    op.execute("CREATE EXTENSION IF NOT EXISTS vector;")

    # 1. Repositories
    op.create_table(
        'repositories',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('url', sa.String(512), nullable=False, unique=True),
        sa.Column('owner', sa.String(255), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('default_branch', sa.String(100), default='main'),
        sa.Column('description', sa.Text, nullable=True),
        sa.Column('status', sa.String(50), nullable=False, default='NOT_INDEXED'),
        sa.Column('last_indexed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_repositories_url', 'repositories', ['url'])
    op.create_index('ix_repositories_owner', 'repositories', ['owner'])
    op.create_index('ix_repositories_name', 'repositories', ['name'])
    op.create_index('ix_repositories_status', 'repositories', ['status'])

    # 2. Contributors
    op.create_table(
        'contributors',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('username', sa.String(255), nullable=False, unique=True),
        sa.Column('email', sa.String(255), nullable=True),
        sa.Column('avatar_url', sa.String(512), nullable=True),
        sa.Column('first_seen_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_contributors_username', 'contributors', ['username'])

    # 3. Branches
    op.create_table(
        'branches',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('commit_sha', sa.String(64), nullable=True),
        sa.Column('is_default', sa.Boolean, default=False),
    )
    op.create_index('ix_branches_repo', 'branches', ['repository_id'])

    # 4. Files
    op.create_table(
        'files',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('path', sa.String(1024), nullable=False),
        sa.Column('language', sa.String(100), nullable=True),
        sa.Column('size_bytes', sa.Integer, default=0),
        sa.Column('last_commit_sha', sa.String(64), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_files_repo', 'files', ['repository_id'])
    op.create_index('ix_files_path', 'files', ['path'])

    # 5. Symbols
    op.create_table(
        'symbols',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('files.id', ondelete='CASCADE'), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('symbol_type', sa.String(50), nullable=False),
        sa.Column('signature', sa.Text, nullable=True),
        sa.Column('start_line', sa.Integer, nullable=False),
        sa.Column('end_line', sa.Integer, nullable=False),
        sa.Column('docstring', sa.Text, nullable=True),
        sa.Column('code_content', sa.Text, nullable=True),
    )
    op.create_index('ix_symbols_file', 'symbols', ['file_id'])
    op.create_index('ix_symbols_name', 'symbols', ['name'])

    # 6. PullRequests
    op.create_table(
        'pull_requests',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('number', sa.Integer, nullable=False),
        sa.Column('title', sa.String(512), nullable=False),
        sa.Column('body', sa.Text, nullable=True),
        sa.Column('state', sa.String(50), default='open'),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contributors.id', ondelete='SET NULL'), nullable=True),
        sa.Column('is_merged', sa.Boolean, default=False),
        sa.Column('merged_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_prs_repo_num', 'pull_requests', ['repository_id', 'number'])

    # 7. Commits
    op.create_table(
        'commits',
        sa.Column('sha', sa.String(64), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('contributor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contributors.id', ondelete='SET NULL'), nullable=True),
        sa.Column('author_name', sa.String(255), nullable=False),
        sa.Column('author_email', sa.String(255), nullable=False),
        sa.Column('committed_at', sa.DateTime, nullable=False),
        sa.Column('message', sa.Text, nullable=False),
        sa.Column('pull_request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('pull_requests.id', ondelete='SET NULL'), nullable=True),
    )
    op.create_index('ix_commits_repo', 'commits', ['repository_id'])
    op.create_index('ix_commits_date', 'commits', ['committed_at'])

    # 8. CommitFiles
    op.create_table(
        'commit_files',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('commit_sha', sa.String(64), sa.ForeignKey('commits.sha', ondelete='CASCADE'), nullable=False),
        sa.Column('file_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('files.id', ondelete='SET NULL'), nullable=True),
        sa.Column('filename', sa.String(1024), nullable=False),
        sa.Column('status', sa.String(50), default='modified'),
        sa.Column('additions', sa.Integer, default=0),
        sa.Column('deletions', sa.Integer, default=0),
        sa.Column('patch', sa.Text, nullable=True),
    )
    op.create_index('ix_commit_files_sha', 'commit_files', ['commit_sha'])

    # 9. Issues
    op.create_table(
        'issues',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('number', sa.Integer, nullable=False),
        sa.Column('title', sa.String(512), nullable=False),
        sa.Column('body', sa.Text, nullable=True),
        sa.Column('state', sa.String(50), default='open'),
        sa.Column('author_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contributors.id', ondelete='SET NULL'), nullable=True),
        sa.Column('labels', sa.JSON, default=list),
        sa.Column('created_at', sa.DateTime, nullable=False),
        sa.Column('closed_at', sa.DateTime, nullable=True),
    )
    op.create_index('ix_issues_repo_num', 'issues', ['repository_id', 'number'])

    # 10. IssueComments
    op.create_table(
        'issue_comments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('issue_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('issues.id', ondelete='CASCADE'), nullable=False),
        sa.Column('author_name', sa.String(255), nullable=False),
        sa.Column('body', sa.Text, nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_issue_comments_issue', 'issue_comments', ['issue_id'])

    # 11. PullRequestFiles
    op.create_table(
        'pull_request_files',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('pull_request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('filename', sa.String(1024), nullable=False),
        sa.Column('status', sa.String(50), default='modified'),
        sa.Column('additions', sa.Integer, default=0),
        sa.Column('deletions', sa.Integer, default=0),
        sa.Column('patch', sa.Text, nullable=True),
    )
    op.create_index('ix_pr_files_pr', 'pull_request_files', ['pull_request_id'])

    # 12. PullRequestReviews
    op.create_table(
        'pull_request_reviews',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('pull_request_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('pull_requests.id', ondelete='CASCADE'), nullable=False),
        sa.Column('reviewer_name', sa.String(255), nullable=False),
        sa.Column('state', sa.String(50), default='COMMENTED'),
        sa.Column('body', sa.Text, nullable=True),
        sa.Column('submitted_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_pr_reviews_pr', 'pull_request_reviews', ['pull_request_id'])

    # 13. ReviewComments
    op.create_table(
        'review_comments',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('review_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('pull_request_reviews.id', ondelete='CASCADE'), nullable=False),
        sa.Column('path', sa.String(1024), nullable=False),
        sa.Column('line', sa.Integer, nullable=True),
        sa.Column('body', sa.Text, nullable=False),
        sa.Column('author_name', sa.String(255), nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_review_comments_review', 'review_comments', ['review_id'])

    # 14. ContributorJourneys
    op.create_table(
        'contributor_journeys',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('contributor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contributors.id', ondelete='CASCADE'), nullable=False),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('first_issue_at', sa.DateTime, nullable=True),
        sa.Column('first_pr_at', sa.DateTime, nullable=True),
        sa.Column('first_merged_at', sa.DateTime, nullable=True),
        sa.Column('second_pr_at', sa.DateTime, nullable=True),
        sa.Column('total_prs', sa.Integer, default=0),
        sa.Column('total_merged', sa.Integer, default=0),
        sa.Column('avg_review_turnaround_hrs', sa.Float, nullable=True),
    )
    op.create_index('ix_journeys_contrib', 'contributor_journeys', ['contributor_id', 'repository_id'])

    # 15. Relationships
    op.create_table(
        'relationships',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('source_type', sa.String(50), nullable=False),
        sa.Column('source_id', sa.String(255), nullable=False),
        sa.Column('target_type', sa.String(50), nullable=False),
        sa.Column('target_id', sa.String(255), nullable=False),
        sa.Column('relationship_type', sa.String(50), nullable=False),
        sa.Column('is_inferred', sa.Boolean, default=False),
        sa.Column('confidence', sa.Float, default=1.0),
        sa.Column('metadata_json', sa.JSON, default=dict),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_relationships_repo', 'relationships', ['repository_id'])
    op.create_index('ix_relationships_type', 'relationships', ['relationship_type'])

    # 16. Embeddings (with pgvector)
    op.create_table(
        'embeddings',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('content_type', sa.String(50), nullable=False),
        sa.Column('entity_id', sa.String(255), nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('embedding', Vector(1536), nullable=True),
        sa.Column('metadata_json', sa.JSON, default=dict),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_embeddings_repo', 'embeddings', ['repository_id'])

    # 17. RepositoryAnalysisJobs
    op.create_table(
        'repository_analysis_jobs',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('job_type', sa.String(50), nullable=False, default='ingestion'),
        sa.Column('status', sa.String(50), nullable=False, default='QUEUED'),
        sa.Column('progress_pct', sa.Integer, default=0),
        sa.Column('current_step', sa.String(255), nullable=True),
        sa.Column('error_message', sa.Text, nullable=True),
        sa.Column('started_at', sa.DateTime, nullable=True),
        sa.Column('completed_at', sa.DateTime, nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_jobs_repo', 'repository_analysis_jobs', ['repository_id'])
    op.create_index('ix_jobs_status', 'repository_analysis_jobs', ['status'])

    # 18. AgentSessions
    op.create_table(
        'agent_sessions',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(255), nullable=True),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_agent_sessions_repo', 'agent_sessions', ['repository_id'])

    # 19. AgentMessages
    op.create_table(
        'agent_messages',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('session_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('agent_sessions.id', ondelete='CASCADE'), nullable=False),
        sa.Column('role', sa.String(50), nullable=False),
        sa.Column('content', sa.Text, nullable=False),
        sa.Column('evidence_json', sa.JSON, default=dict),
        sa.Column('tool_calls_json', sa.JSON, default=dict),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_agent_messages_session', 'agent_messages', ['session_id'])

    # 20. Insights
    op.create_table(
        'insights',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('title', sa.String(255), nullable=False),
        sa.Column('summary', sa.Text, nullable=False),
        sa.Column('category', sa.String(50), default='architecture'),
        sa.Column('evidence_json', sa.JSON, default=dict),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_insights_repo', 'insights', ['repository_id'])

    # 21. Recommendations
    op.create_table(
        'recommendations',
        sa.Column('id', postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column('repository_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('repositories.id', ondelete='CASCADE'), nullable=False),
        sa.Column('contributor_id', postgresql.UUID(as_uuid=True), sa.ForeignKey('contributors.id', ondelete='SET NULL'), nullable=True),
        sa.Column('target_type', sa.String(50), nullable=False),
        sa.Column('target_id', sa.String(255), nullable=False),
        sa.Column('reason', sa.Text, nullable=False),
        sa.Column('created_at', sa.DateTime, nullable=False),
    )
    op.create_index('ix_recommendations_repo', 'recommendations', ['repository_id'])


def downgrade() -> None:
    op.drop_table('recommendations')
    op.drop_table('insights')
    op.drop_table('agent_messages')
    op.drop_table('agent_sessions')
    op.drop_table('repository_analysis_jobs')
    op.drop_table('embeddings')
    op.drop_table('relationships')
    op.drop_table('contributor_journeys')
    op.drop_table('review_comments')
    op.drop_table('pull_request_reviews')
    op.drop_table('pull_request_files')
    op.drop_table('issue_comments')
    op.drop_table('issues')
    op.drop_table('commit_files')
    op.drop_table('commits')
    op.drop_table('pull_requests')
    op.drop_table('symbols')
    op.drop_table('files')
    op.drop_table('branches')
    op.drop_table('contributors')
    op.drop_table('repositories')

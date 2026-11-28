export type NavigationTab =
  | "overview"
  | "repository"
  | "code"
  | "history"
  | "issues"
  | "pull-requests"
  | "investigator"
  | "contributor"
  | "maintainer"
  | "settings"
  | "diff"
  | "provenance";

export interface RepositorySummary {
  id: string;
  url: string;
  owner: string;
  name: string;
  default_branch: string;
  description: string | null;
  status: "not_indexed" | "queued" | "indexing" | "ready" | "failed" | "NOT_INDEXED" | "QUEUED" | "INDEXING" | "READY" | "FAILED" | string;
  last_indexed_at: string | null;
  stats?: {
    files_count: number;
    symbols_count: number;
    commits_count: number;
    issues_count: number;
    open_issues_count?: number;
    closed_issues_count?: number;
    prs_count: number;
    open_prs_count?: number;
    merged_prs_count?: number;
    contributors_count: number;
  };
}

export interface RepositoryStatusData {
  repository_id: string;
  status: string;
  last_indexed_at?: string | null;
  files_count: number;
  symbols_count: number;
  commits_count: number;
  issues_count: number;
  open_issues_count?: number;
  closed_issues_count?: number;
  pull_requests_count: number;
  open_pull_requests_count?: number;
  merged_pull_requests_count?: number;
  reviews_count: number;
  contributors_count: number;
  rate_limit_warning?: string | null;
  active_job?: {
    id: string;
    job_type: string;
    status: string;
    progress_pct: number;
    current_step?: string;
    error_message?: string;
  } | null;
}

export interface SymbolItem {
  id: string;
  name: string;
  symbol_type: "function" | "class" | "method" | "variable";
  signature?: string;
  start_line: number;
  end_line: number;
  file_path: string;
  docstring?: string;
  code_content?: string;
  what_it_does?: string;
  why_it_exists?: string;
  related_commits?: Array<{ sha: string; message: string; date: string }>;
  related_prs?: Array<{ number: number; title: string }>;
  related_issues?: Array<{ number: number; title: string }>;
  reviews?: Array<{ reviewer: string; comment: string; state: string }>;
  tests?: Array<{ path: string }>;
}

export interface FileItem {
  id: string;
  path: string;
  language: string;
  size_bytes?: number;
  symbols?: SymbolItem[];
  content?: string;
}

export interface CommitItem {
  sha: string;
  message: string;
  author_name: string;
  author_email?: string;
  committed_at: string;
  diff?: string;
  files_changed?: string[];
  pr_number?: number;
  issue_number?: number;
}

export interface PullRequestItem {
  number: number;
  title: string;
  body?: string;
  state: "open" | "closed" | "merged";
  is_merged: boolean;
  author_name: string;
  created_at: string;
  merged_at?: string;
  diff?: string;
  reviews?: Array<{ reviewer: string; comment: string; state: string }>;
}

export interface IssueItem {
  number: number;
  title: string;
  body?: string;
  state: "open" | "closed";
  created_at: string;
  closed_at?: string;
  comments_count?: number;
}

export interface InvestigationTraceStep {
  step: string;
  status: "pending" | "running" | "completed" | "failed";
  details?: string;
}

export interface InvestigationResult {
  repository_id: string;
  question: string;
  answer: string;
  sections: {
    what_it_does?: string;
    why_it_exists?: string;
    history?: string;
    related_code?: string;
    related_commits?: string;
    related_prs?: string;
    related_issues?: string;
    review_context?: string;
    what_to_know_before_editing?: string;
    evidence?: string;
  };
  trace: InvestigationTraceStep[];
  evidence: {
    symbols: any[];
    files: any[];
    commits: any[];
    diffs?: any[];
    pull_requests: any[];
    issues: any[];
    reviews: any[];
    tests: any[];
  };
  cached: boolean;
}

export interface ContributionPlanStep {
  step: number;
  title: string;
  description: string;
  evidence: string;
  action_items: string[];
}

export interface IssueExplanation {
  repository_id: string;
  issue_number: number;
  issue_summary: {
    title: string;
    state: string;
    author: string;
    created_at: string;
    body: string;
    comments_count: number;
  };
  what_the_project_expects: string[];
  relevant_files: Array<{ path: string; reason?: string }>;
  relevant_functions: any[];
  historical_context: Array<{ sha: string; message: string; date: string }>;
  similar_prs: Array<{ number: number; title: string; state: string; is_merged: boolean }>;
  important_tests: Array<{ path: string }>;
  suggested_plan: ContributionPlanStep[];
  possible_impact: {
    level: "low" | "medium" | "high";
    summary: string;
    risk_factors: string[];
  };
}

export interface PrepareEditData {
  repository_id: string;
  symbol_name: string;
  file_path: string | null;
  purpose: string;
  dependencies: string[];
  important_callers: Array<{ name: string; file?: string }>;
  history: Array<{ sha: string; message: string; author?: string; date?: string }>;
  previous_bugs: Array<{ sha: string; summary: string; fixed_at?: string }>;
  related_prs: Array<{ number: number; title: string; state?: string; merged_at?: string }>;
  important_tests: Array<string | { path: string }>;
  potential_impact: {
    risk_level: "low" | "medium" | "high";
    impact_scope?: string;
    warning?: string;
    blast_radius_modules?: number;
  };
  things_to_watch: string[];
  conflict_risks?: {
    churn_level: "low" | "moderate" | "high" | string;
    overlapping_prs: Array<{ number: number; title: string; filename?: string; author?: string }>;
    active_prs_count: number;
    warnings: string[];
  };
  security_guardrails?: Array<{
    id: string;
    title: string;
    level: "critical" | "warning" | "info" | string;
    detail: string;
  }>;
  checklist?: Array<{
    id: string;
    category: string;
    title: string;
    description: string;
  }>;
  verification_commands?: string[];
}

export interface WhatCanBreakData {
  repository_id: string;
  symbol_name: string;
  file_path: string | null;
  potential_impact: {
    level: "low" | "medium" | "high";
    summary: string;
    affected_subsystems: string[];
  };
  evidence: {
    callers: string[];
    dependencies: string[];
    tests: string[];
    historical_bugs: Array<{ sha: string; message: string }>;
    previous_breaking_changes: string[];
  };
  confidence: {
    score: number;
    level: "High" | "Medium" | "Low";
    rationale: string;
  };
}

export interface MaintainerReviewData {
  repository_id: string;
  pr_number: number;
  pr: {
    number: number;
    title: string;
    body?: string;
    state: string;
    created_at: string;
  };
  contributor: {
    username: string;
    is_first_time_contributor: boolean;
    previous_merged_prs: number;
  };
  issue: any;
  changed_files: string[];
  relevant_functions: string[];
  historical_context: Array<{ sha: string; summary: string; note: string }>;
  similar_prs: Array<{ number: number; title: string; is_merged: boolean }>;
  potential_impact: {
    level: "low" | "medium" | "high";
    summary: string;
  };
  review_considerations: string[];
  important_tests: string[];
}

export interface ReviewBriefData {
  repository_id: string;
  pr_number: number;
  contributor_context: {
    username: string;
    is_first_time: boolean;
    badge: string;
  };
  contribution_summary: string;
  issue_context: any;
  changed_files: string[];
  historical_context: any[];
  similar_prs: any[];
  potential_review_points: string[];
  draft_review_response: string;
  requires_human_approval: boolean;
}

export interface PendingApprovalAction {
  id: string;
  repository_id: string;
  action_type: "comment" | "review" | "assign_reviewer" | "label" | "issue_creation";
  target_id: string;
  content: string;
  rationale: string;
  metadata: Record<string, any>;
  status: "pending_approval" | "approved" | "rejected" | "executed";
  created_at: string;
  approved_at?: string;
  approved_by?: string;
  executed_at?: string;
  execution_result?: any;
}

export interface NextContributionData {
  repository_id: string;
  contributor: string;
  merged_pr_number?: number;
  celebration: {
    headline: string;
    subtext: string;
    total_merged_prs: number;
  };
  subsystem: string;
  recommendations: Array<{
    issue_number: number;
    title: string;
    subsystem: string;
    difficulty: string;
    labels: string[];
    reason: string;
  }>;
}

export interface ContributorVelocityData {
  repository_id: string;
  total_contributors: number;
  active_core: number;
  review_turnaround_hrs: number;
  first_timer_retention_pct: number;
  monthly_velocity_pct: number;
  monthly_breakdown: Array<{
    month: string;
    commits: number;
    prs: number;
    reviews: number;
  }>;
}

export interface RepositoryHealthData {
  repository_id: string;
  health_score: number;
  high_risk_files_count: number;
  high_risk_files: string[];
  indexing_status: string;
  hotspots: Array<{
    title: string;
    severity: "high" | "medium" | "low";
    impact: string;
    recommendation: string;
  }>;
}

export interface ProvenanceNode {
  id: string;
  label: string;
  type: "file" | "symbol" | "commit" | "issue" | "pull_request";
  path?: string;
  language?: string;
  name?: string;
  symbol_type?: string;
  signature?: string;
  start_line?: number;
  end_line?: number;
  sha?: string;
  author?: string;
  message?: string;
  number?: number;
  title?: string;
  state?: string;
}

export interface ProvenanceEdge {
  id: string;
  source: string;
  target: string;
  source_id?: string;
  target_id?: string;
  relationship_type: string;
  label: string;
}

export interface ProvenanceGraphData {
  nodes: ProvenanceNode[];
  edges: ProvenanceEdge[];
  stats: {
    nodes_count: number;
    edges_count: number;
  };
}


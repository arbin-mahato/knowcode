import { InvestigationResult, RepositorySummary } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api";

export async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, { ...init, cache: "no-store" });
  if (!response.ok) {
    throw new Error(`API ${response.status}: ${await response.text()}`);
  }
  return response.json();
}

type ItemsResponse<T> = { items?: T[] };

function items<T>(data: ItemsResponse<T> | T[]): T[] {
  return Array.isArray(data) ? data : data.items || [];
}

export async function fetchRepositories(): Promise<RepositorySummary[]> {
  return items(await request<ItemsResponse<RepositorySummary> | RepositorySummary[]>("/repositories"));
}

export function createRepository(url: string): Promise<RepositorySummary> {
  return request("/repositories", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
}

export function fetchRepositoryStatus(repositoryId: string): Promise<any> {
  return request(`/repositories/${repositoryId}/status`);
}

async function fetchRepositoryCollection(repositoryId: string, resource: string, page: number, pageSize: number): Promise<any[]> {
  const data = await request<ItemsResponse<any>>(`/repositories/${repositoryId}/${resource}?page=${page}&page_size=${pageSize}`);
  return data.items || [];
}

export function fetchRepositoryFiles(repositoryId: string, page = 1, pageSize = 100) {
  return fetchRepositoryCollection(repositoryId, "files", page, pageSize);
}

export async function fetchFileContent(repositoryId: string, path: string): Promise<string> {
  try {
    const data = await request<any>(`/repositories/${repositoryId}/files/${path}`);
    return data?.content || "";
  } catch (err) {
    console.error("Failed to fetch file content:", err);
    return "";
  }
}

export function fetchRepositoryCommits(repositoryId: string, page = 1, pageSize = 50) {
  return fetchRepositoryCollection(repositoryId, "commits", page, pageSize);
}

export function fetchRepositoryIssues(repositoryId: string, page = 1, pageSize = 500) {
  return fetchRepositoryCollection(repositoryId, "issues", page, pageSize);
}

export function fetchRepositoryPulls(repositoryId: string, page = 1, pageSize = 500) {
  return fetchRepositoryCollection(repositoryId, "pulls", page, pageSize);
}

export function fetchRepositorySymbols(repositoryId: string, page = 1, pageSize = 100) {
  return fetchRepositoryCollection(repositoryId, "symbols", page, pageSize);
}

export function investigateQuery(
  repositoryId: string,
  question: string,
  context?: { symbol_name?: string; file_path?: string; line_number?: number }
): Promise<InvestigationResult> {
  return request("/agent/investigate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, question, context: context || {} }),
  });
}

export function fetchIssueExplanation(repositoryId: string, issueNumber: number): Promise<any> {
  return request("/copilot/contributor/explain-issue", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, issue_number: issueNumber }),
  });
}

export function fetchPrepareBeforeEdit(repositoryId: string, symbolName: string, filePath?: string): Promise<any> {
  return request("/copilot/contributor/prepare-edit", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, symbol_name: symbolName, file_path: filePath }),
  });
}

export function fetchWhatCanBreak(repositoryId: string, symbolName: string, filePath?: string): Promise<any> {
  return request("/copilot/contributor/what-can-break", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, symbol_name: symbolName, file_path: filePath }),
  });
}

export function fetchNextContributionRecommendations(repositoryId: string, contributorUsername: string, mergedPrNumber?: number): Promise<any> {
  return request("/copilot/recommendations/next", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, contributor_username: contributorUsername, merged_pr_number: mergedPrNumber }),
  });
}

export function fetchMaintainerReview(repositoryId: string, prNumber: number): Promise<any> {
  return request("/copilot/maintainer/review-pr", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, pr_number: prNumber }),
  });
}

export function fetchReviewBrief(repositoryId: string, prNumber: number): Promise<any> {
  return request("/copilot/maintainer/review-brief", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ repository_id: repositoryId, pr_number: prNumber }),
  });
}

export async function fetchPendingApprovalActions(repositoryId?: string): Promise<any[]> {
  const query = repositoryId ? `?repository_id=${encodeURIComponent(repositoryId)}` : "";
  return request(`/copilot/approval/actions${query}`);
}

export function proposeAction(data: {
  repository_id: string;
  action_type: string;
  target_resource: string;
  target_id: string;
  proposed_content: string;
  proposed_by?: string;
  metadata?: any;
}): Promise<any> {
  return request("/copilot/approval/propose", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

export function approveAction(actionId: string, approvedBy = "Maintainer", modifiedContent?: string): Promise<any> {
  return request(`/copilot/approval/${actionId}/approve`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ approved_by: approvedBy, modified_content: modifiedContent }),
  });
}

export function rejectAction(actionId: string, rejectedBy = "Maintainer", reason?: string): Promise<any> {
  return request(`/copilot/approval/${actionId}/reject`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ rejected_by: rejectedBy, reason }),
  });
}

export function fetchContributorVelocity(repositoryId: string): Promise<any> {
  return request(`/copilot/contributor/velocity?repository_id=${encodeURIComponent(repositoryId)}`);
}

export function fetchRepositoryHealth(repositoryId: string): Promise<any> {
  return request(`/copilot/maintainer/health?repository_id=${encodeURIComponent(repositoryId)}`);
}

export function fetchRepositoryProvenance(repositoryId: string): Promise<any> {
  return request(`/graph/${encodeURIComponent(repositoryId)}/provenance`);
}

export function fetchRepositoryCommit(repositoryId: string, sha: string): Promise<any> {
  return request(`/repositories/${encodeURIComponent(repositoryId)}/commits/${encodeURIComponent(sha)}`);
}

export function fetchRepositoryPullDiff(repositoryId: string, prNumber: number): Promise<any> {
  return request(`/repositories/${encodeURIComponent(repositoryId)}/pulls/${encodeURIComponent(prNumber)}`);
}



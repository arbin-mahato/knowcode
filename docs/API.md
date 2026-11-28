# KnowCode REST API Reference

All endpoints are prefixed with `/api` unless otherwise specified.
Interactive Swagger documentation is available locally at `http://localhost:8000/docs`.

---

## 1. System & Health

### `GET /api/health`
Returns system health, database status, and pgvector connectivity.

**Response `200 OK`:**
```json
{
  "service": "KnowCode",
  "version": "0.1.0",
  "status": "ok",
  "environment": "development",
  "ai_provider": {
    "model": "openai/gpt-oss-20b",
    "groq_configured": true
  },
  "components": {
    "database": {
      "status": "healthy",
      "pgvector_installed": true
    },
    "redis": {
      "status": "healthy",
      "connected": true
    }
  }
}
```

---

## 2. Repositories & Ingestion

### `POST /api/repositories/`
Triggers real-time GitHub ingestion of a repository.

**Request Body:**
```json
{
  "url": "https://github.com/facebook/react",
  "default_branch": "main"
}
```

### `GET /api/repositories/{id}`
Returns repository metadata and indexing status (`NOT_INDEXED`, `QUEUED`, `INDEXING`, `READY`, `FAILED`, `UPDATING`).

### `GET /api/repositories/{id}/symbols`
Searches or lists extracted Tree-sitter symbols with pagination.

**Query Parameters:**
- `query` (optional): Symbol name filter
- `file_path` (optional): Filter symbols by relative file
- `skip`: Pagination offset (default: 0)
- `limit`: Page size (default: 50, max: 200)

### `GET /api/repositories/{id}/files`
Retrieves repository file tree.

---

## 3. Provenance & History

### `GET /api/provenance/{repository_id}/graph`
Retrieves connected provenance graph nodes and edges for React Flow visualization.

**Response `200 OK`:**
```json
{
  "nodes": [
    { "id": "sym-1", "type": "symbol", "title": "sortRecords", "subtitle": "function" },
    { "id": "commit-1", "type": "commit", "title": "998877", "subtitle": "fix: prevent out-of-order records" }
  ],
  "edges": [
    { "id": "e-1", "source": "sym-1", "target": "commit-1", "relationship_type": "INTRODUCED_BY" }
  ]
}
```

### `GET /api/provenance/{repository_id}/timeline`
Returns chronological commit, PR, and issue timeline with author citations.

---

## 4. AI Repository Investigator

### `POST /api/agent/investigate`
Executes evidence-grounded 10-step investigation workflow before querying Groq LLM.

**Request Body:**
```json
{
  "repository_id": "3fa85f64-5717-4562-b3fc-2c963f66afa6",
  "question": "Why does sortRecords() exist?",
  "context": {
    "symbol_name": "sortRecords",
    "file_path": "packages/react-reconciler/src/ReactFiberWorkLoop.js"
  }
}
```

**Response `200 OK`:**
```json
{
  "answer": "### What it does\nsortRecords() enforces deterministic sorting...\n\n### Why it exists\nIntroduced to prevent disordered pipeline updates (Issue #70, PR #88)...",
  "trace": [
    { "step": "Understanding request", "status": "completed", "details": "Analyzing request: 'Why does sortRecords() exist?'" },
    { "step": "Finding function", "status": "completed", "details": "Locating target symbol 'sortRecords'" },
    { "step": "Reading current implementation", "status": "completed", "details": "Reading source code" },
    { "step": "Searching history", "status": "completed", "details": "Traversing chronological provenance timeline" },
    { "step": "Finding commits", "status": "completed", "details": "Retrieving commits" },
    { "step": "Finding PR", "status": "completed", "details": "Identifying pull requests" },
    { "step": "Finding issue", "status": "completed", "details": "Locating original motivating issues" },
    { "step": "Checking reviews", "status": "completed", "details": "Inspecting peer reviews" },
    { "step": "Finding tests", "status": "completed", "details": "Locating unit tests" },
    { "step": "Preparing answer", "status": "completed", "details": "Synthesizing grounded explanation" }
  ],
  "sections": {
    "what_it_does": "Guarantees deterministic ordering...",
    "why_it_exists": "Addresses race conditions reported in Issue #70...",
    "history": "Merged in PR #88 by contributor alice...",
    "what_to_know_before_editing": "Ensure comparator benchmark assertions pass."
  },
  "evidence": {
    "symbols": [...],
    "commits": [...],
    "pull_requests": [...],
    "issues": [...],
    "tests": [...]
  }
}
```

---

## 5. Contributor & Maintainer Copilot

### `POST /api/copilot/contributor/explain-issue`
Returns newcomer issue explanation, expectations, and relevant functions.

### `POST /api/copilot/contributor/plan`
Generates a structured 6-step contribution plan.

### `POST /api/copilot/contributor/prepare-before-edit`
Generates architectural guardrails, related PRs, and "what can break" warnings before modifying code.

### `POST /api/copilot/maintainer/review-brief`
Generates an objective, evidence-based Review Brief for an incoming pull request.

### `POST /api/copilot/maintainer/approve-action`
Human approval action execution (proposals cannot execute without explicit human approval).

### `POST /api/copilot/recommendations/next`
Recommends beginner-friendly next issues in the same subsystem following a merged PR.

---

## 6. GitHub Webhooks

### `POST /api/webhooks/github`
Handles real-time GitHub push, pull_request, and issue events for incremental indexing.

**Headers:**
- `X-GitHub-Event`: `push` | `pull_request` | `issues` | `issue_comment` | `pull_request_review` | `ping`
- `X-Hub-Signature-256` (optional): HMAC SHA-256 signature calculated with `GITHUB_WEBHOOK_SECRET`.

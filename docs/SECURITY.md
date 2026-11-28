# KnowCode Security Architecture & Review

## 1. Threat Model & Guiding Principles

KnowCode operates as a read-heavy intelligence platform that indexes public or private GitHub repositories. The security posture is defined by:
1. **Least Privilege Read Access**: Ingestion relies exclusively on read-only GitHub permissions unless write actions are explicitly authorized.
2. **Zero Automated Writes (Strict Human Approval)**: AI agents are cryptographically and architecturally prevented from creating issues, submitting PR reviews, or modifying repositories autonomously.
3. **No Secret Leakage**: API tokens (`GROQ_API_KEY`, `GITHUB_TOKEN`, `GITHUB_WEBHOOK_SECRET`) reside exclusively on the server runtime and are never delivered to the client browser.

---

## 2. Security Controls & Implementations

### A. Strict Human Approval Boundary
- All proposed GitHub write operations (comments, reviews, reviewer assignments, label changes) are instantiated with status:
  `pending_approval`.
- Neither the AI agent, LLM background task, nor webhook listener can transition a proposal to `executed`.
- Only an authenticated maintainer calling `POST /api/copilot/maintainer/approve-action` with an explicit human trigger can execute the action.

### B. Safe Markdown & HTML Sanitization
- In the frontend, markdown outputs from LLMs and diffs are rendered using sanitized containers or plain text with explicit escaping.
- Inline script tags, malicious `javascript:` URI schemas, and arbitrary HTML injection are prevented.

### C. Input & URL Validation
- All inbound repository URLs are validated against strict regex patterns (`https://github.com/:owner/:repo`) in Pydantic models before executing network or database operations.
- Path traversal sequences (`../`, `..\`) in file queries are strictly rejected.

### D. GitHub Webhook Cryptographic Verification
- The webhook listener endpoint `/api/webhooks/github` supports `HMAC-SHA256` signature verification via the `X-Hub-Signature-256` header.
- Uses constant-time comparison (`hmac.compare_digest`) to prevent timing side-channel attacks.

### E. Rate Limiting & Token Protection
- Context compressor aggressively reduces prompt sizes before querying LLM APIs.
- Built-in retry with exponential backoff handles upstream rate limits without crashing or dropping user requests.

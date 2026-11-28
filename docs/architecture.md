# KnowCode Architecture

"Know the code. Know its history. Contribute with confidence."

## 1. Overview & Core Philosophy

KnowCode turns any GitHub repository into a connected engineering knowledge system.
Unlike generic LLM wrappers, KnowCode is rooted in **Evidence First, Explanation Second**:
- The GitHub repository, its git commit history, and issue/PR discussions are the ground-truth sources.
- The LLM only synthesizes and formats verified repository evidence.

```mermaid
flowchart TD
    User([User / Developer]) -->|Repo URL + Query| FE[Frontend: Next.js + Tailwind + Poppins]
    FE -->|REST API| BE[Backend: FastAPI Modular Monolith]
    BE -->|Enqueue Jobs| RQ[Redis Queue RQ]
    RQ -->|Async Processing| Worker[Python Worker]
    Worker -->|Ingest / Parse| GitHub[GitHub REST & GraphQL API]
    Worker -->|Extract Symbols| TreeSitter[Tree-sitter AST Parser]
    Worker -->|Store Relational & Graph| Postgres[(PostgreSQL + pgvector)]
    Worker -->|Store Embeddings| Postgres
    BE -->|Query Evidence & Context| Postgres
    BE -->|Investigate / Grounding Tools| Groq[Groq API: openai/gpt-oss-20b]
    Groq -->|Grounded Evidence Response| BE
    BE -->|Structured Output| FE
```

## 2. Zero-Cost Infrastructure Architecture

Designed to operate entirely at zero infrastructure cost for hackathon and local deployment:

1. **Local PostgreSQL with pgvector**:
   - Stores all entities (Repositories, Files, Symbols, Commits, PRs, Issues, Reviews, Relationships).
   - Provides native vector search for semantic retrieval without paid vector DB services (e.g. Pinecone).
2. **Local Redis & RQ (Redis Queue)**:
   - Manages asynchronous, non-blocking ingestion and investigation tasks without cloud message brokers.
3. **Groq Free Tier with Fallback**:
   - Primary LLM: `openai/gpt-oss-20b` via Groq's high-speed free tier.
   - Provider abstraction: Switchable to local Ollama (`http://localhost:11434`) or alternative models if rate limits are hit.
4. **Token & Rate Limit Protections**:
   - Deterministic metadata filtering and AST symbol extraction prior to prompting.
   - Context compression and deduplication before LLM queries.
   - Transparent rate limit detection and user feedback.

## 3. Database Entity Schema (Domain Model)

- `Repository`: Metadata, branch, indexing status (`NOT_INDEXED`, `QUEUED`, `INDEXING`, `READY`, `FAILED`, `UPDATING`).
- `File`: Relative path, language, byte size, latest commit SHA.
- `Symbol`: Function, method, class, interface, signature, start/end lines, docstrings.
- `Commit` & `CommitFile`: SHA, author, timestamp, commit message, patch/diff.
- `PullRequest` & `PullRequestFile`: Number, title, body, author, state, merged_at, diff.
- `PullRequestReview` & `ReviewComment`: Reviewer, state, review comments, line anchors.
- `Issue` & `IssueComment`: Number, title, body, author, labels, closed_at, comments.
- `Contributor` & `ContributorJourney`: GitHub username, avatar, first issue, first PR, merge metrics.
- `Relationship`: Directed provenance edges (`INTRODUCED_BY`, `MODIFIED_BY`, `FIXES`, `REFERENCES`, `TOUCHES`, `REVIEWED_IN`, `TESTED_BY`, `DEPENDS_ON`).
- `Embedding`: Content type, chunk text, vector embedding with pgvector.

## 4. Visual Language & UX Specifications

- **Primary Font**: `Poppins` (Google Font), monospace for code blocks.
- **Color Palette**:
  - Beige: `#F5EFE4`
  - Dark Beige: `#E8DECF`
  - Black: `#111111`
  - White: `#FFFFFF`
  - Muted Grey: `#6B665F`
- **Design Inspiration**: Linear, Notion, GitHub — editorial, minimal, developer-focused, calm.

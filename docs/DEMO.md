# KnowCode Hackathon Demo Script (The 17-Step Walkthrough)

This script is your exact, zero-stress guide for presenting KnowCode during hackathon judging.
The demo uses pre-indexed, verified repository data (`facebook/react` Fiber Reconciler) so it runs reliably with 100% offline safety.

---

### Step 1: Open KnowCode
- Open your browser to `http://localhost:3000`.
- **Talking Point**: *"Judges, when developers join a large project or inspect unfamiliar code, git blame only gives lines and commit hashes—it rarely answers **why** that code was written or what architectural discussions led to it. KnowCode turns repositories into an evidence-first knowledge engine."*

### Step 2: Paste Repository URL
- Point to the repository input with `https://github.com/facebook/react`.
- Note the quick-pick options for FastAPI and Flask.

### Step 3: Analyze
- Click **"Investigate Code"** or click the **"Launch Demo Flow"** instant launcher banner.

### Step 4 & 5: Show Indexing & Status READY
- Observe the repository status chip transition to **`READY`** with the **`DEMO DATA`** indicator.
- **Talking Point**: *"Tree-sitter extracts AST symbols in Python, JavaScript, TypeScript, Java, and Go, while PostgreSQL with pgvector maps commits, PRs, issues, and diffs into a unified knowledge graph."*

### Step 6: Ask "Why does this function exist?"
- Query: `"Why does sortRecords() exist?"` (also available via 1-click suggested prompts).

### Step 7: Show 10-Step Investigation Trace
- Expand the **Investigation Trace** accordion:
  1. `✓ Understanding request`
  2. `✓ Finding function`
  3. `✓ Reading current implementation`
  4. `✓ Searching history`
  5. `✓ Finding commits`
  6. `✓ Finding PR`
  7. `✓ Finding issue`
  8. `✓ Checking reviews`
  9. `✓ Finding tests`
  10. `✓ Preparing answer`
- **Talking Point**: *"Notice that KnowCode doesn't jump directly to an LLM. It methodically investigates and gathers evidence across the repository first."*

### Step 8: Show Connected Provenance Chain
- Highlight the visual banner:
  **`sortRecords()`** (Function) `→` **`Commit 998877`** `→` **`PR #88`** `→` **`Issue #70`**

### Step 9: Show Historical Timeline
- Switch to the **History** tab (or press key `4`).
- Demonstrate chronological diff slicing showing when and why the comparator logic was modified.

### Step 10: Show Provenance Graph
- Switch to the **Provenance Graph** view in the sidebar.
- Demonstrate the interactive React Flow visualization connecting functions, commits, issues, and tests.

### Step 11: Show Grounded Answer Sections
- Back in the Investigator view, highlight:
  - **What It Does**: Deterministic fiber queue sorting.
  - **Why It Exists**: Addresses the race condition described in Issue #70.
  - **Evidence Citations**: Verified commit SHA, PR number, and reviewer citations.

### Step 12 & 13: Click "Prepare me before I edit" (Contributor Copilot)
- Click the button **"Prepare Me Before I Edit"** at the bottom of the answer.
- You are seamlessly transitioned to **Contributor Copilot** (tab `8`).
- Highlight:
  - Issue explanation for newcomers.
  - Required tests and regression expectations.
  - The structured **6-Step Contribution Plan**:
    1. Understand issue
    2. Inspect relevant code
    3. Read related PR
    4. Inspect tests
    5. Implement
    6. Run tests

### Step 14 & 15: Show Sample Newcomer PR (Maintainer Copilot)
- Switch to the **Maintainer** tab (or press key `9`).
- View newcomer PR #88 (`fix: prevent out-of-order records in pipeline`).

### Step 16: Generate Review Brief & Human Approval Proposal
- Click **"Generate Maintainer Review Brief"**.
- Point out:
  - Objective PR summary.
  - "What Can Break" blast-radius analysis.
  - Architectural impact.
  - The **Human Approval Proposal** for review feedback.
- **Talking Point**: *"Security rule: KnowCode never posts comments or reviews to GitHub autonomously. Maintainers must explicitly click 'Approve & Execute'."*

### Step 17: Show "Recommended Next Contribution"
- Click the **"Next Recommendations"** tab in Maintainer/Contributor view.
- Highlight the personalized next issues suggested in the same subsystem (`Clean up pending update queue on unmounted root`, `Add benchmark suite for batch lane comparator`).
- **Closing Point**: *"KnowCode turns unfamiliar code into clear context, guides contributors to make safe edits, and helps maintainers review with confidence."*

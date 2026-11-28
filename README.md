# KnowCode

> "Know the code. Know its history. Contribute with confidence."

KnowCode is a repository intelligence platform that connects code, history, issues, and pull requests into an evidence-first knowledge graph.

## Quick Start (Local Setup)

### Prerequisites
- Python 3.11+
- Node.js 18+ and npm
- Docker & Docker Compose (for PostgreSQL + pgvector and Redis)
- Groq API Key (Free tier at [console.groq.com](https://console.groq.com))

### 1. Clone & Configure Environment
```bash
cp .env.example .env
# Add your GROQ_API_KEY and GITHUB_TOKEN in .env
```

### 2. Run the Whole Project (Simple 2 Commands)

Open two terminal tabs:

**Terminal 1 (Backend & Database):**
```bash
./run-backend.sh
```
*(Starts Postgres+pgvector & Redis in Docker, executes DB migrations, and launches FastAPI at http://localhost:8000)*

**Terminal 2 (Frontend UI):**
```bash
./run-frontend.sh
```
*(Launches Next.js frontend at http://localhost:3000)*

> **Or run everything in 1 command:**
> ```bash
> ./run-all.sh
> ```

- **Frontend**: http://localhost:3000
- **Backend API**: http://localhost:8000
- **API Docs (Swagger)**: http://localhost:8000/docs
- **Health Check**: http://localhost:8000/api/health

### 3. Run Manually for Local Development

#### Start PostgreSQL & Redis
```bash
docker compose up -d postgres redis
```

#### Run Backend
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cd backend
uvicorn app.main:app --reload --port 8000
```

#### Run Worker
```bash
cd backend
source ../.venv/bin/activate
python worker.py
```

#### Run Frontend
```bash
cd frontend
npm install
npm run dev
```

### 4. Running Tests & Quality Checks
```bash
# Backend pytest suite (46 tests)
cd backend && PYTHONPATH=. ../.venv/bin/python -m pytest tests/ -v

# Backend linter
source ../.venv/bin/activate && ruff check .

# Frontend linter & build
cd ../frontend && npm test
```

## 🎮 Hackathon Demo & Key Features
- **1-Click Pre-Indexed Demo**: Test with `facebook/react` (Fiber Reconciler / `sortRecords`) instantly without waiting for network clones.
- **10-Step AI Investigation Trace**: Methodical evidence gathering before synthesizing answers.
- **Keyboard Shortcuts**:
  - `⌘K` / `Ctrl+K`: Global quick search
  - `1-9`: Switch between navigation tabs
  - `Esc`: Close open modals or drawers
- **Complete Judging Walkthrough**: Follow our zero-stress 17-step presentation script in [docs/DEMO.md](docs/DEMO.md).

## 📚 Complete Documentation
- **[docs/DEMO.md](docs/DEMO.md)**: Step-by-step 17-step judging walkthrough script.
- **[docs/API.md](docs/API.md)**: Full REST API and GitHub Webhook reference.
- **[docs/SECURITY.md](docs/SECURITY.md)**: Security review, threat model, and human approval boundary.
- **[docs/architecture.md](docs/architecture.md)**: System architecture and provenance graph design.

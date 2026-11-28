#!/bin/bash
set -e

# Change to project root directory
cd "$(dirname "$0")"

echo "🐘 [1/3] Starting PostgreSQL (pgvector) & Redis..."
docker compose up -d postgres redis

echo "🔄 [2/3] Running database migrations..."
source .venv/bin/activate
cd backend
alembic upgrade head

echo "🚀 [3/3] Starting KnowCode FastAPI Backend on http://localhost:8000..."
echo "📖 Swagger API Docs: http://localhost:8000/docs"
echo "❤️ Health Check:      http://localhost:8000/api/health"
echo "---------------------------------------------------------"
exec uvicorn app.main:app --port 8000 --reload

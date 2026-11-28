#!/bin/bash
set -e

# Change to project root directory
ROOT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT_DIR"

echo "🧹 [0/4] Ensuring ports 8000 and 3000 are free..."
lsof -ti :8000 | xargs kill -9 2>/dev/null || true
lsof -ti :3000 | xargs kill -9 2>/dev/null || true

echo "🐘 [1/4] Starting PostgreSQL (pgvector) & Redis..."
docker compose up -d postgres redis

echo "🔄 [2/4] Running database migrations..."
source .venv/bin/activate
cd "$ROOT_DIR/backend"
alembic upgrade head

echo "🚀 [3/4] Launching FastAPI Backend on http://localhost:8000..."
uvicorn app.main:app --reload --port 8000 &
BACKEND_PID=$!

echo "⏳ Waiting for backend to become healthy..."
for i in {1..30}; do
    if curl -s http://localhost:8000/api/health | grep -q "healthy"; then
        echo "✅ Backend is online!"
        break
    fi
    sleep 0.5
done

echo "✨ [4/4] Launching Next.js Frontend on http://localhost:3000..."
cd "$ROOT_DIR/frontend"
# Clear webpack cache to prevent module mismatch after builds
rm -rf .next/cache 2>/dev/null || true
npm run dev &
FRONTEND_PID=$!

cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    kill -9 $BACKEND_PID $FRONTEND_PID 2>/dev/null || true
    lsof -ti :8000 | xargs kill -9 2>/dev/null || true
    lsof -ti :3000 | xargs kill -9 2>/dev/null || true
    echo "👋 Stopped."
}

trap cleanup SIGINT SIGTERM

echo ""
echo "========================================================="
echo " 🎉 KnowCode is running!"
echo " 🌐 Frontend:  http://localhost:3000"
echo " 🔌 Backend:   http://localhost:8000"
echo " 📖 API Docs:  http://localhost:8000/docs"
echo " 💚 Health:    http://localhost:8000/api/health"
echo " Press Ctrl+C at any time to stop both."
echo "========================================================="
echo ""

wait

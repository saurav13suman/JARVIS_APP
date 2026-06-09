#!/bin/bash
# JARVIS v2 — Start everything

set -e

echo "🔵 Starting Jarvis v2..."

# Check ollama
if ! pgrep -x "ollama" > /dev/null; then
  echo "⚠️  Ollama not running. Starting..."
  ollama serve &
  sleep 2
fi

# Backend — install only if requirements have changed
BACKEND_DIR="$(dirname "$0")/backend"
MARKER="$BACKEND_DIR/.deps_installed"
REQ="$BACKEND_DIR/requirements.txt"

if [ ! -f "$MARKER" ] || [ "$REQ" -nt "$MARKER" ]; then
  echo "🔵 Installing/updating backend dependencies..."
  pip3 install -r "$REQ" --break-system-packages -q
  touch "$MARKER"
else
  echo "✅ Backend dependencies up to date."
fi

echo "🔵 Starting backend (FastAPI)..."
cd "$BACKEND_DIR"
uvicorn main:app --host 127.0.0.1 --port 8000 --reload &
BACKEND_PID=$!

# Frontend
echo "🔵 Starting frontend (React)..."
cd "$(dirname "$0")/frontend"
npm install --silent
npm run dev &
FRONTEND_PID=$!

echo ""
echo "✅ Jarvis is online."
echo "   Frontend: http://localhost:3000"
echo "   Backend:  http://localhost:8000"
echo "   API docs: http://localhost:8000/docs"
echo ""
echo "Press Ctrl+C to stop all services."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; echo 'Shutting down.'" INT
wait

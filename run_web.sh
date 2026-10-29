#!/usr/bin/env bash
# Script to build and start the MCDM Web Decision Support Platform

set -e

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$REPO_DIR"

# Detect Python interpreter (prefer conda)
if [ -x "/opt/anaconda3/bin/python" ]; then
    PYTHON="/opt/anaconda3/bin/python"
    UVICORN="/opt/anaconda3/bin/uvicorn"
elif command -v uvicorn >/dev/null 2>&1; then
    PYTHON="python3"
    UVICORN="uvicorn"
else
    PYTHON="python3"
    UVICORN="$PYTHON -m uvicorn"
fi

MODE="${1:-prod}"

if [ "$MODE" = "dev" ]; then
    echo "=========================================================="
    echo "Starting MCDM Web Platform in Development Mode"
    echo "Backend:  http://localhost:8000"
    echo "Frontend: http://localhost:5173"
    echo "=========================================================="
    trap 'kill 0' SIGINT SIGTERM EXIT
    $UVICORN backend.main:app --reload --port 8000 &
    cd frontend && npm run dev
else
    echo "=========================================================="
    echo "Building Frontend & Starting Unified MCDM Web Platform"
    echo "Serving at http://localhost:8000"
    echo "=========================================================="
    cd frontend
    npm run build
    cd "$REPO_DIR"
    $UVICORN backend.main:app --host 0.0.0.0 --port 8000
fi

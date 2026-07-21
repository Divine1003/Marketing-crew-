#!/usr/bin/env bash
# local/start.sh — start local test mode (macOS / Linux / Git Bash).
# Run from the repo root:   bash local/start.sh
#
# Runs the real Scout -> Researcher -> Editor chain, then starts the backend and the dashboard.
# The backend window is the one that prints your sign-in link. Ctrl-C here stops both.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "1/3  Running the crew chain (Scout -> Researcher -> Editor)..."
python -X utf8 local/demo_ledger.py

echo
echo "2/3  Starting the crew backend (it seeds the DB, serves data, and prints your sign-in link)..."
python -X utf8 local/server.py &
BACKEND=$!

sleep 2
echo
echo "3/3  Starting the dashboard (first start compiles, ~10s)..."
( cd frontend && npm run dev ) &
FRONTEND=$!

trap 'kill $BACKEND $FRONTEND 2>/dev/null || true' INT TERM
echo
echo "Open http://localhost:3000 , sign in with dare@demo.test, then open the SIGN-IN LINK printed above."
wait

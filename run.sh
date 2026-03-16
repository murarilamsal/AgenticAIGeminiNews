#!/bin/bash
# Navigate to the project directory
cd "$(dirname "$0")"

# Activate the 3.12 virtual environment
source .venv/bin/activate

# Start the FastAPI server
echo "🚀 Starting Political Blog AI Backend & Scheduler..."

#./.venv/bin/python -m uvicorn backend.main:app --reload
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000

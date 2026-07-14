#!/usr/bin/env bash
set -e
cd "$(dirname "$0")/.."
python3 -m pip install -q -r requirements.txt
python3 -m app.seed
exec uvicorn app.main:app --reload --port 8000

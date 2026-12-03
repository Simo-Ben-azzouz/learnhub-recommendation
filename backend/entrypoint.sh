#!/bin/sh
set -eu

alembic upgrade head
python -m app.seed
python -m app.recommendations.train
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers

#!/bin/sh
# Démarre l'API (localhost:8000) et le frontend Next (0.0.0.0:7860).
# Le frontend proxifie /api/v1 vers l'API : cookie first-party, pas de CORS.
set -eu

alembic upgrade head
python -m app.seed
python -m app.recommendations.train

uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers &
API_PID=$!

cd /app/web
HOSTNAME=0.0.0.0 PORT=7860 node server.js &
WEB_PID=$!

term() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
  exit 0
}
trap term INT TERM

while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 2
done

kill "$API_PID" "$WEB_PID" 2>/dev/null || true
exit 1

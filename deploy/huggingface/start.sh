#!/bin/sh
set -eu

PORT="${PORT:-7860}"
export PORT

# Space autonome : sans DATABASE_URL, PostgreSQL embarqué (disque éphémère).
EMBEDDED_PG=0
BAKED_DB=0
if [ -z "${DATABASE_URL:-}" ]; then
  PGBIN="$(ls -d /usr/lib/postgresql/*/bin 2>/dev/null | head -n 1)"
  if [ -z "$PGBIN" ]; then
    echo "DATABASE_URL absent et PostgreSQL embarqué introuvable." >&2
    exit 1
  fi
  export PATH="$PGBIN:$PATH"
  PGDATA="${PGDATA:-/app/pgdata}"
  export PGDATA
  if [ ! -s "$PGDATA/PG_VERSION" ]; then
    echo "Initialisation du PostgreSQL embarqué (données éphémères)..."
    initdb -D "$PGDATA" -U learnhub --auth=trust --encoding=UTF8 --locale=C.UTF-8 >/dev/null
  else
    BAKED_DB=1
  fi
  pg_ctl -D "$PGDATA" -o "-p 5432 -k /tmp -c listen_addresses=127.0.0.1" \
    -l "$PGDATA/server.log" -w start
  createdb -h 127.0.0.1 -p 5432 -U learnhub learnhub 2>/dev/null || true
  export DATABASE_URL="postgresql+psycopg://learnhub@127.0.0.1:5432/learnhub"
  EMBEDDED_PG=1
fi

# Hors développement l'API exige un secret fort et un cookie sécurisé.
if [ -z "${JWT_SECRET:-}" ]; then
  JWT_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
  export JWT_SECRET
fi
if [ -n "${SPACE_ID:-}" ]; then
  ENVIRONMENT="${ENVIRONMENT:-production}"
  COOKIE_SECURE="${COOKIE_SECURE:-true}"
  export ENVIRONMENT COOKIE_SECURE
fi

alembic upgrade head
if [ "$EMBEDDED_PG" = "1" ] && [ "$BAKED_DB" = "1" ] && [ -f /app/artifacts/r1.joblib ]; then
  echo "Base et artefact préinitialisés dans l'image : seed et entraînement ignorés."
else
  python -m app.seed
  python -m app.recommendations.train
fi

uvicorn app.main:app --host 127.0.0.1 --port 8000 --proxy-headers &
API_PID=$!

cd /app/web
HOSTNAME=0.0.0.0 PORT="$PORT" node server.js &
WEB_PID=$!

term() {
  kill "$API_PID" "$WEB_PID" 2>/dev/null || true
  if [ "$EMBEDDED_PG" = "1" ]; then
    pg_ctl -D "$PGDATA" -m fast stop >/dev/null 2>&1 || true
  fi
  exit 0
}
trap term INT TERM

while kill -0 "$API_PID" 2>/dev/null && kill -0 "$WEB_PID" 2>/dev/null; do
  sleep 2
done

kill "$API_PID" "$WEB_PID" 2>/dev/null || true
if [ "$EMBEDDED_PG" = "1" ]; then
  pg_ctl -D "$PGDATA" -m fast stop >/dev/null 2>&1 || true
fi
exit 1

# syntax=docker/dockerfile:1

# Image unique : API FastAPI + frontend Next.js derrière le proxy same-origin.
# Cible : Hugging Face Spaces (port 7860, utilisateur 1000, disque éphémère).
# PostgreSQL est embarqué pour un Space autonome ; un DATABASE_URL externe reste prioritaire.

FROM node:24-bookworm-slim AS web-build
WORKDIR /web
COPY web/package.json web/package-lock.json ./
RUN npm install --no-audit --no-fund
COPY web/ ./
ENV NEXT_TELEMETRY_DISABLED=1
ARG NEXT_PUBLIC_API_URL=
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
RUN npm run build

FROM python:3.14-slim AS runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    PATH="/app/.venv/bin:$PATH" \
    NODE_ENV=production \
    NEXT_TELEMETRY_DISABLED=1 \
    API_INTERNAL_URL="http://127.0.0.1:8000" \
    ARTIFACTS_DIR="/app/artifacts"

RUN apt-get update \
    && apt-get install -y --no-install-recommends libgomp1 postgresql \
    && rm -rf /var/lib/apt/lists/*

# Node n'est nécessaire qu'au runtime du serveur Next standalone.
COPY --from=web-build /usr/local/bin/node /usr/local/bin/node
COPY --from=ghcr.io/astral-sh/uv:0.13.7 /uv /uvx /bin/

WORKDIR /app
COPY backend/pyproject.toml backend/uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY backend/alembic.ini ./
COPY backend/alembic ./alembic
COPY backend/app ./app
COPY backend/artifacts ./artifacts

COPY --from=web-build /web/.next/standalone ./web
COPY --from=web-build /web/.next/static ./web/.next/static
COPY --from=web-build /web/public ./web/public

COPY deploy/huggingface/start.sh ./
RUN useradd --create-home --uid 1000 learnhub \
    && chmod +x start.sh \
    && mkdir -p /app/artifacts /app/pgdata \
    && chown -R learnhub:learnhub /app/artifacts /app/pgdata /app/web

USER learnhub
EXPOSE 7860
CMD ["./start.sh"]

#!/usr/bin/env bash
# Publie LearnHub sur Hugging Face Spaces (image Docker unique, port 7860).
#
# Prérequis :
#   - un Space Docker public créé sur https://huggingface.co/new-space
#   - un token d'écriture HF dans HF_TOKEN
#   - HF_SPACE au format <utilisateur>/<space>
#
# Usage : HF_TOKEN=hf_xxx HF_SPACE=user/learnhub ./scripts/publish_space.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

# Secrets locaux non versionnés : HF_TOKEN=... et HF_SPACE=utilisateur/space
if [ -f "$ROOT/.deploy.env" ]; then
  ENV_FILE="$(mktemp)"
  tr -d '\r' < "$ROOT/.deploy.env" > "$ENV_FILE"
  set -a
  # shellcheck disable=SC1090
  . "$ENV_FILE"
  set +a
  rm -f "$ENV_FILE"
fi

SPACE="${HF_SPACE:?HF_SPACE manquant (ex. utilisateur/learnhub)}"
TOKEN="${HF_TOKEN:?HF_TOKEN manquant}"
STAGE="$(mktemp -d)"

cleanup() {
  rm -rf "$STAGE"
}
trap cleanup EXIT

if command -v rsync >/dev/null 2>&1; then
  rsync -a \
    --exclude '.git' \
    --exclude 'node_modules' \
    --exclude '.next' \
    --exclude '.venv' \
    --exclude '__pycache__' \
    --exclude '.pytest_cache' \
    --exclude '.ruff_cache' \
    --exclude '.mypy_cache' \
    --exclude 'evaluation_results' \
    --exclude '*.tsbuildinfo' \
    "$ROOT/" "$STAGE/"
else
  # Windows/Git Bash : rsync absent, on publie exactement le commit courant.
  git -C "$ROOT" archive HEAD | tar -x -C "$STAGE"
fi

cp "$ROOT/deploy/huggingface/README.md" "$STAGE/README.md"
cp "$ROOT/deploy/huggingface/Dockerfile" "$STAGE/Dockerfile"
cp "$ROOT/deploy/huggingface/start.sh" "$STAGE/start.sh"
chmod +x "$STAGE/start.sh"

mkdir -p "$STAGE/backend/artifacts"
if [ -f "$ROOT/backend/artifacts/r1.joblib" ]; then
  cp "$ROOT/backend/artifacts/r1.joblib" "$STAGE/backend/artifacts/r1.joblib"
fi

cd "$STAGE"
git init -q -b main
git add -A
git -c user.name="LearnHub" -c user.email="learnhub@users.noreply.github.com" \
  commit -q -m "deploy: LearnHub sur Hugging Face Spaces"
git push -q --force "https://${SPACE%%/*}:${TOKEN}@huggingface.co/spaces/${SPACE}" main

echo "Space publié : https://huggingface.co/spaces/${SPACE}"

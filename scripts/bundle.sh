#!/usr/bin/env bash
set -euo pipefail
umask 077
root=$PWD
out=$1
tag=$(uv run --locked python scripts/artifacts.py)
tmp=$(mktemp -d)
project="cv-$(openssl rand -hex 8)"
image="cloudvault:$tag"
mkdir "$tmp/kit" "$tmp/run"
cleanup() {
  if [[ -f "$tmp/run/.env" ]]; then
    (cd "$tmp/run" && docker compose -p "$project" down -v --remove-orphans) || true
  fi
  rm -rf "$tmp"
}
trap cleanup EXIT
POSTGRES_PASSWORD=$(openssl rand -hex 24)
APP_SECRET_KEY=$(openssl rand -hex 32)
APP_INIT_TOKEN=$(openssl rand -hex 24)
CLOUDVAULT_PORT=0
export POSTGRES_PASSWORD APP_SECRET_KEY APP_INIT_TOKEN CLOUDVAULT_PORT
cp docker-compose.yml .env.example docs/Run.md "$tmp/kit/"
echo "CLOUDVAULT_IMAGE=$image" >> "$tmp/kit/.env.example"
tar -czf "$out/cloudvault-$tag-compose.tar.gz" -C "$tmp/kit" docker-compose.yml .env.example Run.md
docker build --platform linux/amd64 -t "$image" -f Docker/Dockerfile.backend .
docker save "$image" | gzip > "$out/cloudvault-$tag-linux-amd64.tar.gz"
docker image rm "$image"
docker load -i "$out/cloudvault-$tag-linux-amd64.tar.gz"
tar -xzf "$out/cloudvault-$tag-compose.tar.gz" -C "$tmp/run"
(
  cd "$tmp/run"
  cp .env.example .env
  docker compose -p "$project" up -d --wait --wait-timeout 150
  addr=$(docker compose -p "$project" port backend 8000)
  "$root/.venv/bin/python" "$root/scripts/smoke.py" "$addr" "$tmp/state"
  docker compose -p "$project" restart backend
  docker compose -p "$project" up -d --wait --wait-timeout 150
  addr=$(docker compose -p "$project" port backend 8000)
  "$root/.venv/bin/python" "$root/scripts/smoke.py" "$addr" "$tmp/state"
)
(cd "$out" && sha256sum ./*.whl ./*.tar.gz | sed 's|  \./|  |' > SHA256SUMS.txt)
uv run --locked python scripts/artifacts.py "$tag" "$out"

#!/usr/bin/env bash
set -euo pipefail
out=$1
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
uv build --no-create-gitignore --out-dir "$out"
uv run --locked python -c 'from scripts.artifacts import inspect_packages, project_tag, Path; import sys; inspect_packages(Path(sys.argv[1]),project_tag())' "$out"
uv export --locked --no-dev --no-emit-project --format requirements-txt > "$tmp/runtime.txt"
uv venv --python 3.14 "$tmp/venv"
uv pip sync --python "$tmp/venv/bin/python" --require-hashes "$tmp/runtime.txt"
uv pip install --python "$tmp/venv/bin/python" --no-deps "$out"/*.whl
uv pip check --python "$tmp/venv/bin/python"
(
  cd "$tmp"
  unset PYTHONPATH APP_PG_DSN APP_SECRET_KEY
  "$tmp/venv/bin/cloudvault" --help >/dev/null
  APP_SECRET_KEY=$(openssl rand -hex 32) "$tmp/venv/bin/python" -c 'import sys; from app.main import app; from importlib.metadata import version; sys_version=version("cloudvoult"); sys.exit(app.openapi()["info"]["version"] != sys_version)'
)

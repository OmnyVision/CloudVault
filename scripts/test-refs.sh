#!/usr/bin/env bash
# All refs in this test are confined to a disposable, offline repository.
set -euo pipefail
validate="$PWD/scripts/validate-ref.sh"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cd "$tmp"
git init -q -b main
git config user.name CloudVault
git config user.email tests@localhost
git commit -qm base --allow-empty
git update-ref refs/remotes/origin/main HEAD
GITHUB_SHA=$(git rev-parse HEAD)
export GITHUB_SHA GITHUB_OUTPUT="$tmp/output" GITHUB_REF=refs/heads/main
export GITHUB_EVENT_NAME=workflow_dispatch TAG=v1.2.3 DRY_RUN=false REF_PROTECTED=true
bash "$validate"
git tag -a "$TAG" -m test
if bash "$validate"; then exit 1; fi
export GITHUB_EVENT_NAME=push GITHUB_REF="refs/tags/$TAG"
bash "$validate"
grep -Fxq "object=$(git rev-parse "refs/tags/$TAG")" "$GITHUB_OUTPUT"
git switch -qc outside
git commit -qm outside --allow-empty
GITHUB_SHA=$(git rev-parse HEAD)
export TAG=v1.2.4 GITHUB_REF=refs/tags/v1.2.4
git tag "$TAG"
if bash "$validate"; then exit 1; fi

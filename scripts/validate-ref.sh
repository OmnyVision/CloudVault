#!/usr/bin/env bash
set -euo pipefail
[[ "$(git rev-parse HEAD)" == "$GITHUB_SHA" ]]
git merge-base --is-ancestor "$GITHUB_SHA" refs/remotes/origin/main || {
  echo "Commit outside main" >&2
  exit 1
}
if [[ "$GITHUB_EVENT_NAME" == workflow_dispatch ]]; then
  [[ "$GITHUB_REF" == refs/heads/main && "$(git rev-parse origin/main)" == "$GITHUB_SHA" ]]
  if [[ "$DRY_RUN" != true ]]; then
    [[ "$REF_PROTECTED" == true ]] || { echo "Protect main before releasing" >&2; exit 1; }
    if git show-ref --verify --quiet "refs/tags/$TAG"; then
      echo "Tag exists. Never move it. Inspect the original release run." >&2
      exit 1
    fi
  fi
else
  [[ "$GITHUB_EVENT_NAME" == push && "$GITHUB_REF" == "refs/tags/$TAG" ]]
  [[ "$REF_PROTECTED" == true ]] || { echo "Protect version tags before releasing" >&2; exit 1; }
  [[ "$(git rev-parse "refs/tags/$TAG^{commit}")" == "$GITHUB_SHA" ]]
  echo "object=$(git rev-parse "refs/tags/$TAG")" >> "$GITHUB_OUTPUT"
fi

#!/usr/bin/env bash
set -euo pipefail
assets=$1
python3 scripts/artifacts.py "$TAG" "$assets"
repo="repos/$GITHUB_REPOSITORY"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

gh api --paginate "$repo/releases?per_page=100" --jq '.[].tag_name' > "$tmp/releases"
if grep -Fxq "$TAG" "$tmp/releases"; then
  echo "Draft or release exists. Inspect it manually. No files replaced." >&2
  exit 1
fi

if [[ "$GITHUB_EVENT_NAME" == workflow_dispatch ]]; then
  [[ "$(gh api "$repo/git/ref/heads/main" --jq .object.sha)" == "$GITHUB_SHA" ]]
  TAG_OBJECT=$(gh api -X POST "$repo/git/tags" -f tag="$TAG" -f message="CloudVault $TAG" \
    -f object="$GITHUB_SHA" -f type=commit --jq .sha)
  gh api -X POST "$repo/git/refs" -f ref="refs/tags/$TAG" -f sha="$TAG_OBJECT" >/dev/null
fi

verify_ref() {
  [[ "$(gh api "$repo/git/ref/tags/$TAG" --jq .object.sha)" == "$TAG_OBJECT" ]]
  [[ "$(gh api "$repo/commits/$TAG" --jq .sha)" == "$GITHUB_SHA" ]]
  gh api "$repo/compare/$GITHUB_SHA...main" | jq -e '.status=="identical" or .status=="ahead"' >/dev/null
}
verify_ref
pre=false
latest=legacy
if [[ "$TAG" == *-* ]]; then pre=true; latest=false; fi
notes=$(gh api -X POST "$repo/releases/generate-notes" -f tag_name="$TAG" --jq .body)
{
  printf '%s\n\n' "$notes"
  cat docs/Compatibility.md
} > "$tmp/notes"
id=$(gh api -X POST "$repo/releases" -f tag_name="$TAG" -f name="CloudVault $TAG" \
  -F draft=true -F prerelease="$pre" -F body=@"$tmp/notes" --jq .id)
gh release upload "$TAG" "$assets"/* --repo "$GITHUB_REPOSITORY"
gh api "$repo/releases/$id" > "$tmp/draft"
jq -e --arg tag "$TAG" '.draft and .tag_name==$tag and (.assets | length)==5' "$tmp/draft" >/dev/null
for path in "$assets"/*; do
  file=$(basename "$path")
  size=$(stat -c %s "$path")
  asset=$(jq -er --arg name "$file" --argjson size "$size" \
    '.assets[]|select(.name==$name and .size==$size and .state=="uploaded")|.id' "$tmp/draft")
  gh api -H 'Accept: application/octet-stream' "$repo/releases/assets/$asset" > "$tmp/download"
  cmp -s "$path" "$tmp/download" || { echo "Asset mismatch: $file" >&2; exit 1; }
done
verify_ref
gh api -X PATCH "$repo/releases/$id" -F draft=false -F prerelease="$pre" -f make_latest="$latest" \
  | jq -e --argjson pre "$pre" '.draft==false and .prerelease==$pre and (.assets | length)==5'

#!/usr/bin/env bash
set -euo pipefail

git fetch --tags origin
version_pattern='^v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)$'
first_stable_tag() {
  awk '/^v[0-9]+\.[0-9]+\.[0-9]+$/ && !found { print; found = 1 }'
}

existing=$(git tag --points-at "$GITHUB_SHA" --sort=-version:refname | first_stable_tag)
if [[ "$existing" =~ $version_pattern ]]; then
  if gh release view "$existing" --repo "$GITHUB_REPOSITORY" >/dev/null 2>&1; then
    echo "$existing already releases $GITHUB_SHA"
    exit 0
  fi
  gh release create "$existing" --repo "$GITHUB_REPOSITORY" --verify-tag --generate-notes
  exit 0
fi

latest=$(git tag --sort=-version:refname | first_stable_tag)
if [[ -n "$latest" ]] && git merge-base --is-ancestor "$GITHUB_SHA" "$latest"; then
  echo "$latest already contains $GITHUB_SHA"
  exit 0
fi
if [[ -z "$latest" ]]; then
  next=v0.1.0
elif [[ "$latest" =~ $version_pattern ]]; then
  next="v${BASH_REMATCH[1]}.${BASH_REMATCH[2]}.$((BASH_REMATCH[3] + 1))"
else
  echo "Cannot derive next patch release from $latest" >&2
  exit 1
fi
gh release create "$next" --repo "$GITHUB_REPOSITORY" --target "$GITHUB_SHA" --generate-notes

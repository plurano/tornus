#!/usr/bin/env bash
# SPDX-FileCopyrightText: 2026 Lusoris <lusoris@pm.me>
# SPDX-License-Identifier: EUPL-1.2
# The Python workflow test requires an exact match to the block below.
set -euo pipefail
REPO=example/project
SHA=abc
GITHUB_OUTPUT=$(mktemp)
trap 'rm -f "$GITHUB_OUTPUT"' EXIT

# Return the fixture response only for the expected bounded main-branch lookup.
timeout() {
    [[ "$*" == "60 git ls-remote https://github.com/example/project.git refs/heads/main" ]] || return 2
    [[ "$REMOTE" != error ]] || return 3
    printf '%s' "$REMOTE"
}

# Run the deployment guard against the stubbed remote and capture its decision.
check_head() {
# BEGIN guard
remote=$(timeout 60 git ls-remote "https://github.com/${REPO}.git" refs/heads/main)
head=${remote%%[[:space:]]*}
if [[ -z "$head" ]]; then
  echo "::error::Could not read the head of main"
  exit 1
fi
if [[ "$head" == "$SHA" ]]; then
  echo "current=true" >> "$GITHUB_OUTPUT"
else
  echo "current=false" >> "$GITHUB_OUTPUT"
  echo "::notice::Run commit $SHA is not the current main commit $head"
fi
# END guard
}

for remote in abc def empty error; do
    REMOTE="$remote"$'\trefs/heads/main'
    case "$remote" in
        abc) expected=current=true; status=0 ;;
        def) expected=current=false; status=0 ;;
        empty) REMOTE=""; expected=""; status=1 ;;
        error) REMOTE=error; expected=""; status=3 ;;
    esac
    : > "$GITHUB_OUTPUT"
    set +e
    ( set -e; check_head ) >/dev/null
    actual=$?
    set -e
    [[ "$actual" == "$status" && "$(<"$GITHUB_OUTPUT")" == "$expected" ]]
done

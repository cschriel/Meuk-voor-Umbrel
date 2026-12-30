#!/usr/bin/env bash
# Called only from trusted default-branch updater workflows after staging tested files.
set -euo pipefail
package=$1
title=$2
case "$package" in checkmate|reactive-resume|scrypted) ;; *) echo 'Unknown updater' >&2; exit 1 ;; esac
: "${DEFAULT_BRANCH:?}" "${GITHUB_REPOSITORY:?}" "${GH_TOKEN:?}" "${GITHUB_RUN_ID:?}" "${GITHUB_RUN_ATTEMPT:?}"
if git diff --cached --quiet; then
  echo 'No package changes; no pull request.'
  exit 0
fi
git diff --cached --check
# Avoid duplicate PRs and never overwrite an existing update branch.
open_heads=$(gh pr list --repo "$GITHUB_REPOSITORY" --base "$DEFAULT_BRANCH" --state open --limit 100 --json headRefName --jq '.[].headRefName')
if grep -q "^automation/update-$package-" <<< "$open_heads"; then
  echo 'An update PR is already open for this package.'
  exit 0
fi
base=$(git rev-parse HEAD)
remote=$(git ls-remote --exit-code origin "refs/heads/$DEFAULT_BRANCH" | cut -f1)
if [[ "$base" != "$remote" ]]; then
  echo 'Default branch changed during validation; rerun the updater.' >&2
  exit 1
fi
branch="automation/update-$package-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
git check-ref-format --branch "$branch" >/dev/null
git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git commit -m "chore: $title"
git push origin "HEAD:refs/heads/$branch"
gh pr create --repo "$GITHUB_REPOSITORY" --base "$DEFAULT_BRANCH" --head "$branch" --title "$title" --body 'Automated upstream package update. Review the pinned image and package metadata; merge only after required validation passes. No direct push or automatic approval/merge.'

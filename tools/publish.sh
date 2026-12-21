#!/bin/bash
# Build, check and publish the site. Usage: tools/publish.sh "commit message" [content file whose links should be opened]
# Publishes nothing if any check fails. Only content/, data/markets/ and generated pages are ever committed.
set -euo pipefail
cd "$(dirname "$0")/.."
MSG="${1:?commit message needed}"; NEW="${2:-}"
exec 9>"$(git rev-parse --git-dir)/publish.lock"; flock -w 300 9 || { echo "another publish is running"; exit 1; }
[ "$(git branch --show-current)" = staging ] || { echo "FAIL not on the staging branch"; exit 1; }
git fetch -q origin
git merge-base --is-ancestor origin/staging HEAD || { echo "FAIL staging is behind GitHub; run git pull first"; exit 1; }
[ "$(git rev-parse origin/main)" = "$(git merge-base origin/main HEAD)" ] || { echo "FAIL main has commits that staging lacks"; exit 1; }

# A run may add to the record. It may not shrink it or touch anything outside the content folders.
OUT=(index.html 404.html feed.xml sitemap.xml reports pages analysis months economics investigations assets/js/search-index.json)
IN=(content data/markets)
STRAY=$(git status --porcelain -- . $(printf ":(exclude)%s " "${OUT[@]}" "${IN[@]}") | head -5)
[ -z "$STRAY" ] || { echo "FAIL unexpected changes outside content/:"; echo "$STRAY"; exit 1; }
count() { python3 -c "import json,sys; print(sum(len(json.loads(s)) for s in sys.stdin.read().split('\0') if s.strip()))"; }
OLD=$(for f in $(git ls-tree --name-only HEAD content/timeline/); do git show "HEAD:$f"; printf '\0'; done | count)
CUR=$(for f in content/timeline/*.json; do cat "$f"; printf '\0'; done | count) || { echo "FAIL a timeline file is not valid JSON"; exit 1; }
[ "$CUR" -ge "$OLD" ] || { echo "FAIL timeline entries were deleted ($OLD before, $CUR now)"; exit 1; }

python3 tools/update_markets.py || echo "note: market data not refreshed"
python3 tools/build.py
python3 tools/check.py ${NEW:+--links "$NEW"}

git add -A -- "${IN[@]}" "${OUT[@]}"
git diff --cached --quiet || git commit -q -m "$MSG"
[ "$(git rev-parse HEAD)" != "$(git rev-parse origin/main)" ] || { echo "nothing to publish"; exit 0; }
git push -q origin staging
git push -q origin staging:main
echo "PUBLISHED $(git rev-parse --short HEAD): $MSG"

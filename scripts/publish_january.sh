#!/bin/zsh
# Score the logged January deals, test, commit and publish. Stops at the first problem, before anything goes online.
set -euo pipefail
cd "${0:A:h}/.."
FILES=(predictions/live results/january_live.json site/data.js)
push() { GIT_TERMINAL_PROMPT=0 git -c credential.helper= -c credential.helper='!gh auth git-credential' push -q origin "$1"; }

[[ $(git branch --show-current) == main ]] || { echo "STOP: not on main"; exit 1; }
other=$(git status --porcelain -- . ':!predictions/live' ':!results/january_live.json' ':!site/data.js')
[[ -z $other ]] || { echo "STOP: unfinished work in the project, not publishing over it:"; echo "$other"; exit 1; }
.venv/bin/python src/live_january.py build
.venv/bin/python src/export_site.py
.venv/bin/python -m pytest -q tests

git add -- $FILES
if git diff --cached --quiet; then echo "Nothing new to commit"; else
  git commit -qm "Update the January 2027 scoreboard

Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>"
fi
push main
git branch -D gh-pages -q 2>/dev/null || true
git subtree split --prefix site -b gh-pages -q >/dev/null
push gh-pages
for i in {1..18}; do
  if curl -s "https://danboy909.github.io/transfer-desk/data.js?$(date +%s)" | cmp -s - site/data.js; then echo "LIVE: the website shows the new data"; exit 0; fi
  sleep 6
done
echo "PUSHED, but the website hasn't caught up yet"; exit 2

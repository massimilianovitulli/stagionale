#!/bin/bash
# Publishes the files this job changed in /tmp/live onto the branch 'live' (a single commit, no history kept).
# Several jobs write to 'live' (radar every few minutes, observations every hour): each one takes the branch as it is
# right now and lays on top only what it changed since its own clone, so no job overwrites another one's newer files.
# Usage: tools/live_publish.sh "message"
set -e
SRC=/tmp/live; NEW=/tmp/live_pub; REPO="https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git"
cd "$SRC"
if [ ! -d .git ]; then git init -q -b live; git config user.name "Foreclime bot"; git config user.email "massimilianovitulli@users.noreply.github.com"; git commit -q --allow-empty -m base; fi
git config user.name "Foreclime bot"; git config user.email "massimilianovitulli@users.noreply.github.com"
git add -A
CH=$(git diff --cached --name-only --diff-filter=ACMRT HEAD); DEL=$(git diff --cached --name-only --diff-filter=D HEAD)
if [ -z "$CH$DEL" ]; then echo "nulla da pubblicare"; exit 0; fi
for i in 1 2 3; do
  rm -rf "$NEW"; git clone -q --depth 1 -b live "$REPO" "$NEW" 2>/dev/null || { mkdir -p "$NEW"; cd "$NEW"; git init -q -b live; cd "$SRC"; }
  [ -n "$CH" ] && printf '%s\n' "$CH" | rsync -a --files-from=- "$SRC/" "$NEW/"
  [ -n "$DEL" ] && (cd "$NEW" && printf '%s\n' "$DEL" | xargs -r rm -f)
  cd "$NEW" && rm -rf .git && git init -q -b live
  git config user.name "Foreclime bot"; git config user.email "massimilianovitulli@users.noreply.github.com"
  git add -A && git commit -qm "$1"
  git push -q -f "$REPO" live && break
  cd "$SRC"; sleep 5
done
cd "$SRC"; git commit -qm "pubblicato: $1"   # the new baseline: next time only what changes after this
echo "pubblicati $(printf '%s\n' "$CH" | grep -c .) file, rimossi $(printf '%s\n' "$DEL" | grep -c .)"

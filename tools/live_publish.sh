#!/bin/bash
# Publishes /tmp/live as a single commit on the branch 'live' (no history kept). Usage: tools/live_publish.sh "message"
set -e
cd /tmp/live && rm -rf .git && git init -q -b live
git config user.name "Season Weatherz bot"; git config user.email "massimilianovitulli@users.noreply.github.com"
git add -A && git commit -qm "$1"
git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" live

#!/bin/bash
# The world of the map "Adesso": a look every 6 minutes for a new half hour of the satellites, published on the branch adxw (one commit, no history) only when something is new
START=$(date +%s); mkdir -p /tmp/adxw; rm -rf /tmp/adxw/src
while [ $(( $(date +%s) - START )) -lt ${1:-10000} ]; do
  T0=$(date +%s); timeout 2400 python -u tools/adx_world.py /tmp/adxw; C=$?
  if [ $C -eq 0 ]; then mkdir -p /tmp/pubw; find /tmp/pubw -maxdepth 1 -type f -delete; cp /tmp/adxw/*.webp /tmp/adxw/mot.png /tmp/adxw/M*.png /tmp/adxw/index.json /tmp/pubw/
    ( cd /tmp/pubw && (test -d .git || git init -q -b adxw) && (git checkout -q --orphan n$RANDOM 2>/dev/null || true) && git config user.name "Foreclime bot" && git config user.email "massimilianovitulli@users.noreply.github.com" && git add -A && git commit -qm "Mondo $(date -u +%H:%M)" && git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" HEAD:adxw ) || echo 'pubblicazione non riuscita'; echo "pubblicato $(date -u +%H:%M)"; fi
  P=360; [ $C -eq 0 ] && [ "$(ls /tmp/adxw/src84/z*.npz 2>/dev/null | wc -l)" -lt 7 ] && P=5
  W=$(( P - ($(date +%s) - T0) )); [ $W -gt 0 ] && sleep $W
done
exit 0

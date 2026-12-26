#!/bin/bash
# The world of the map "Adesso": a look every 40 seconds for a new moment of the satellites (one every 10 minutes), published on the branch adxw (one commit, no history) only when something is new.
# Beside it a second loop fetches the two Meteosat pictures, which their server takes minutes to draw
START=$(date +%s); D=${1:-10000}; mkdir -p /tmp/adxw; rm -rf /tmp/adxw/src
( while [ $(( $(date +%s) - START )) -lt "$D" ]; do timeout 700 python -u tools/adx_world.py meteo /tmp/adxw; sleep 45; done ) & MP=$!
# airport readings every 10 minutes, on the branch metar
( while [ $(( $(date +%s) - START )) -lt "$D" ]; do timeout 300 python -u tools/metar.py /tmp/metar && ( cd /tmp/metar && (test -d .git || git init -q -b metar) && (git checkout -q --orphan n$RANDOM 2>/dev/null || true) && git config user.name "Foreclime bot" && git config user.email "massimilianovitulli@users.noreply.github.com" && git add -A && git commit -qm "Aeroporti $(date -u +%H:%M)" && git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" HEAD:metar ) || echo 'aeroporti non riusciti'; sleep 570; done ) & MQ=$!
for i in $(seq 30); do ls /tmp/adxw/met/fes2*.npz >/dev/null 2>&1 && break; sleep 8; done
while [ $(( $(date +%s) - START )) -lt "$D" ]; do
  T0=$(date +%s); timeout 1500 python -u tools/adx_world.py /tmp/adxw; C=$?
  if [ $C -eq 0 ]; then mkdir -p /tmp/pubw; find /tmp/pubw -maxdepth 1 -type f -delete; cp /tmp/adxw/*.webp /tmp/adxw/mot.png /tmp/adxw/M*.png /tmp/adxw/index.json /tmp/pubw/; cp /tmp/adxw/fronts.json /tmp/pubw/ 2>/dev/null || true
    ( cd /tmp/pubw && (test -d .git || git init -q -b adxw) && (git checkout -q --orphan n$RANDOM 2>/dev/null || true) && git config user.name "Foreclime bot" && git config user.email "massimilianovitulli@users.noreply.github.com" && git add -A && git commit -qm "Mondo $(date -u +%H:%M)" && git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" HEAD:adxw ) || echo 'pubblicazione non riuscita'; echo "pubblicato $(date -u +%H:%M:%S), giro di $(( $(date +%s) - T0 )) s"; fi
  P=40; [ $C -eq 0 ] && [ "$(ls /tmp/adxw/src84/z*.npz 2>/dev/null | wc -l)" -lt 7 ] && P=5
  W=$(( P - ($(date +%s) - T0) )); [ $W -gt 0 ] && sleep $W
done
kill $MP $MQ 2>/dev/null; exit 0

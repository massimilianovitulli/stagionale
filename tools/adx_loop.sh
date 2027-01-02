#!/bin/bash
# The one map "Adesso": a new round every 15 minutes, published on the branch adx (one commit, no history)
N=${1:-4}; OK=0
for i in $(seq 1 "$N"); do
  T0=$(date +%s)
  find /tmp/rain2k.npz -mmin -80 2>/dev/null | grep -q . || timeout 400 python -u tools/nowfine.py make /tmp/rain2k.npz 3 || true
  if timeout 1700 python -u tools/adx.py /tmp/adx; then
    mkdir -p /tmp/adxpub; find /tmp/adxpub -maxdepth 1 -type f -delete; cp /tmp/adx/[kcswVmz]*.png /tmp/adx/[rKce]2*.webp /tmp/adx/index.json /tmp/adxpub/
    ( cd /tmp/adxpub && (test -d .git || git init -q -b adx) && (git checkout -q --orphan n$RANDOM 2>/dev/null || true) && git config user.name "Foreclime bot" && git config user.email "massimilianovitulli@users.noreply.github.com" && git add -A && git commit -qm "Adesso $(date -u +%H:%M)" && git push -q -f "https://x-access-token:${GH_TOKEN}@github.com/${GITHUB_REPOSITORY}.git" HEAD:adx ) && OK=$((OK + 1)) || echo 'pubblicazione non riuscita'
  else echo 'giro non riuscito'; fi
  if [ "$i" -lt "$N" ]; then W=$(( 900 - ($(date +%s) - T0) )); [ $W -gt 0 ] && sleep $W; fi
done
[ $OK -gt 0 ]

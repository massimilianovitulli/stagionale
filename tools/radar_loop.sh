#!/bin/bash
# Radar every 5 minutes for about 50 minutes, inside one GitHub job (scheduled runs come only about once an hour when
# GitHub is busy, so the job keeps itself going instead of waiting for the next trigger). Publishes after each round.
START=$(date +%s); i=0; PUB=0
# beside the radar, every 2 minutes: weather alerts for the walks in progress (tools/walk_push.py; nothing to do when there are none)
python -u tools/walk_push.py /tmp/live 3300 & WALK=$!
(python -u tools/nowfine.py make /tmp/rain2k.npz; sleep 1500; python -u tools/nowfine.py make /tmp/rain2k.npz) &      # rain of the 2 km models for the forecast of the radar
unset SUPABASE_SERVICE_KEY VAPID_PRIVATE_KEY      # the radar scripts do not need them
trap 'kill $WALK 2>/dev/null' EXIT
while [ $(( $(date +%s) - START )) -lt 3000 ]; do
  T0=$(date +%s)
  timeout 90 python -u tools/fulmini.py /tmp/live || echo 'fulmini non aggiornati'
  timeout 240 python -u tools/radar.py /tmp/live || echo 'radar Italia non aggiornato'
  timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Germania, Austria, Svizzera non aggiornato'
  REG=taiwan timeout 90 python -u tools/radar_dach.py /tmp/live || echo 'radar Taiwan non aggiornato'
  if [ $((i % 3)) -eq 0 ]; then
    REG=europa timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Europa non aggiornato'
    REG=ukie timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Regno Unito e Irlanda non aggiornato'
    REG=na timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Canada e USA non aggiornato'
    REG=japan timeout 300 python -u tools/radar_dach.py /tmp/live || echo 'radar Giappone non aggiornato'
    REG=hawaii timeout 120 python -u tools/radar_dach.py /tmp/live || echo 'radar Hawaii non aggiornato'
    for g in carib guam alaska; do REG=$g timeout 100 python -u tools/radar_dach.py /tmp/live || echo "radar $g non aggiornato"; done
    timeout 360 python -u tools/allerte.py /tmp/live || echo 'allerte ufficiali non aggiornate'
    timeout 300 python -u tools/valanghe.py /tmp/live || echo 'bollettini valanghe non aggiornati'
  fi
  if tools/live_publish.sh "Radar $(date -u +%H:%M)"; then PUB=$((PUB + 1)); else echo 'pubblicazione non riuscita'; fi
  i=$((i + 1)); W=$(( 300 - ($(date +%s) - T0) ))
  if [ $W -gt 0 ]; then sleep $W; fi
done
# the job fails only when no round at all could be published; a last round longer than 5 minutes is not an error (before, the unmet test on the wait was the last command and gave exit 1)
if [ $PUB -eq 0 ]; then echo 'nessun giro pubblicato in tutto il ciclo'; exit 1; fi
exit 0

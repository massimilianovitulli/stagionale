#!/bin/bash
# Radar every 5 minutes for about 50 minutes, inside one GitHub job (scheduled runs come only about once an hour when
# GitHub is busy, so the job keeps itself going instead of waiting for the next trigger). Publishes after each round.
START=$(date +%s); i=0
while [ $(( $(date +%s) - START )) -lt 3000 ]; do
  T0=$(date +%s)
  timeout 90 python -u tools/fulmini.py /tmp/live || echo 'fulmini non aggiornati'
  timeout 240 python -u tools/radar.py /tmp/live || echo 'radar Italia non aggiornato'
  timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Germania, Austria, Svizzera non aggiornato'
  if [ $((i % 3)) -eq 0 ]; then
    REG=europa timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Europa non aggiornato'
    REG=ukie timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Regno Unito e Irlanda non aggiornato'
    REG=na timeout 240 python -u tools/radar_dach.py /tmp/live || echo 'radar Canada e USA non aggiornato'
    REG=hawaii timeout 120 python -u tools/radar_dach.py /tmp/live || echo 'radar Hawaii non aggiornato'
    timeout 360 python -u tools/allerte.py /tmp/live || echo 'allerte ufficiali non aggiornate'
    timeout 300 python -u tools/valanghe.py /tmp/live || echo 'bollettini valanghe non aggiornati'
  fi
  tools/live_publish.sh "Radar $(date -u +%H:%M)" || echo 'pubblicazione non riuscita'
  i=$((i + 1)); W=$(( 300 - ($(date +%s) - T0) )); [ $W -gt 0 ] && sleep $W
done

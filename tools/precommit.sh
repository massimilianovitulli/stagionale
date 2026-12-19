#!/bin/bash
# syntax check of the app script before publishing
set -e
node -e "const s=require('fs').readFileSync('index.html','utf8');for (const m of s.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(m[1]);console.log('JS ok')"
# two top-level functions or constants with the same name: the later one silently replaces the earlier (no error is shown)
D=$( (grep -oE "^(async )?function [A-Za-z0-9_]+" index.html | awk '{print $NF}'; grep -oE "^const [A-Za-z0-9_]+ =" index.html | awk '{print $2}') | sort | uniq -d)
if [ -n "$D" ]; then echo "Nomi duplicati nell'app: $D"; exit 1; fi
python3 tools/check.py

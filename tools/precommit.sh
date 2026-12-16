#!/bin/bash
# syntax check of the app script before publishing
set -e
node -e "const s=require('fs').readFileSync('index.html','utf8');for (const m of s.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(m[1]);console.log('JS ok')"
python3 tools/check.py

#!/bin/bash
# syntax check of the app script before publishing
set -e
# leftovers of a merge (inside the CSS they pass the script check but break the styles after them)
if grep -nE "^(<<<<<<<|>>>>>>>) " index.html *.js tools/*.py pipeline/*.py; then echo "Segni di conflitto non risolti"; exit 1; fi
node -e "const s=require('fs').readFileSync('index.html','utf8');for (const m of s.matchAll(/<script>([\s\S]*?)<\/script>/g)) new Function(m[1]);console.log('JS ok')"
for f in *.js; do node --check "$f"; done
# two top-level functions or constants with the same name: the later one silently replaces the earlier (no error is shown)
D=$( (grep -oE "^(async )?function [A-Za-z0-9_]+" index.html | awk '{print $NF}'; grep -oE "^const [A-Za-z0-9_]+ =" index.html | awk '{print $2}') | sort | uniq -d)
if [ -n "$D" ]; then echo "Nomi duplicati nell'app: $D"; exit 1; fi
# every Python script of the pipelines must at least compile (a broken one stops its maps without warning)
python3 -c "import ast,glob,sys;bad=[f for f in glob.glob('tools/*.py')+glob.glob('pipeline/*.py') if not (lambda t: (ast.parse(t) and True))(open(f).read())];sys.exit(1 if bad else 0)" || { python3 -c "import ast,glob
for f in glob.glob('tools/*.py')+glob.glob('pipeline/*.py'):
  try: ast.parse(open(f).read())
  except SyntaxError as e: print('Python non valido:', f, e)"; exit 1; }
python3 tools/check.py

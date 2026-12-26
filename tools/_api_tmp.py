import subprocess,sys
print(subprocess.run([sys.executable,'-u','tools/percorsi_citta.py','/tmp/o/percorsi.json'],capture_output=True,text=True).stdout)

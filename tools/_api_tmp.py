import subprocess,sys,os
r=subprocess.run([sys.executable,'-u','tools/fiumi_linee.py','/tmp/o/fiumi_linee.json'],capture_output=True,text=True,env={**os.environ,'SECONDI':'1300'});print(r.stdout[-14000:],r.stderr[-1500:])
os.makedirs('data/geo',exist_ok=True)
import shutil; shutil.copy('/tmp/o/fiumi_linee.json','data/geo/fiumi.json')
r=subprocess.run([sys.executable,'-u','tools/idrometri.py','/tmp/o/idro'],capture_output=True,text=True);print(r.stdout[-6000:],r.stderr[-2500:])

import subprocess,os,json,sys,shutil,glob
o={}
for g in ('taiwan','guam','carib','alaska'):
    r=subprocess.run([sys.executable,'-u','tools/radar_dach.py','/tmp/lv'],env={**os.environ,'REG':g},capture_output=True,text=True); o[g]=(r.stdout+r.stderr)[-1500:]
    for f in sorted(glob.glob(f'/tmp/lv/{g}/radar/v*.png'))[-1:]: shutil.copy(f,f'/tmp/o/{g}.png')
x=""
o['ims']=x[:0]; json.dump(o,open(sys.argv[1],'w'))

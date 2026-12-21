import urllib.request, re, sys
B='https://met-office-radar-obs-data.s3.eu-west-2.amazonaws.com/'
def ls(prefix='', delim='/'):
    u=B+f'?list-type=2&prefix={prefix}&delimiter={delim}&max-keys=50'
    t=urllib.request.urlopen(u,timeout=60).read().decode()
    return re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:], re.findall(r'<Key>([^<]*)</Key>',t), re.findall(r'<Size>([^<]*)</Size>',t)
p=''
for d in range(6):
    P,K,S=ls(p); print('PREFIX',p,'->',P[:6],P[-3:],'KEYS',K[:4],S[:4],flush=True)
    if not P: break
    p=P[-1]

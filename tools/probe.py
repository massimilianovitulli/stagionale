import urllib.request, re
B='https://met-office-land-observations-data.s3.eu-west-2.amazonaws.com/'
def ls(prefix=''):
    t=urllib.request.urlopen(B+f'?list-type=2&prefix={prefix}&delimiter=/&max-keys=40',timeout=60).read().decode()
    return re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:], re.findall(r'<Key>([^<]*)</Key>',t)
p=''
for d in range(7):
    P,K=ls(p); print('PREFIX',p,'->',P[:4],P[-2:],'KEYS',K[:5],len(K),flush=True)
    if not P: break
    p=P[-1]
if K:
    t=urllib.request.urlopen(B+K[-1],timeout=60).read().decode('utf-8','replace'); print('FILE',K[-1]); print(t[:1500])

import urllib.request, re
B='https://met-office-atmospheric-model-data.s3.eu-west-2.amazonaws.com/'
def ls(prefix='', sa=''):
    t=urllib.request.urlopen(B+f'?list-type=2&prefix={prefix}&delimiter=/&max-keys=1000&start-after={sa}',timeout=60).read().decode()
    return re.findall(r'<Prefix>([^<]*)</Prefix>',t)[1:], re.findall(r'<Key>([^<]*)</Key>',t), re.findall(r'<Size>([^<]*)</Size>',t)
P,K,S=ls(); print('ROOT',P,K[:5],flush=True)
for p in P:
    P2,K2,_=ls(p); print(p,'->',P2[:5],P2[-3:],K2[:3],flush=True)
p='uk-deterministic-2km/'
P2,K2,_=ls(p); print('DET',P2[-4:],flush=True)
if P2:
    q=P2[-1]; P3,K3,S3=ls(q); print(q,'->',P3[:6],P3[-3:],len(K3),K3[:6],S3[:6],flush=True)
    if P3:
        P4,K4,S4=ls(P3[-1]); print(P3[-1],'->',P4[:5],len(K4),K4[:40],S4[:10],flush=True)

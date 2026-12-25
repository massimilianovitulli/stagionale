import re,sys; sys.path.insert(0,'tools'); from adx import get
for b in ('noaa-goes19','noaa-goes18'):
    raw=get(f'https://{b}.s3.amazonaws.com/?list-type=2&delimiter=/&prefix=ABI-L2-RRQPEF/2026/',60) or b''; L=re.findall(r'<CommonPrefixes><Prefix>([^<]+)</Prefix>',raw.decode()); print(b,len(L),L[-3:])
    raw=get(f'https://{b}.s3.amazonaws.com/?list-type=2&prefix={L[-1]}',60).decode(); K=re.findall(r'<Key>([^<]*)</Key>',raw); S=re.findall(r'<Size>([^<]*)',raw); print(K[-2:],S[-2:])
for b in ('noaa-gmgsi-pds','noaa-ghe-pds','noaa-enterprise-rainrate-pds','noaa-blended-hydro-pds','noaa-himawari8'):
    raw=get(f'https://{b}.s3.amazonaws.com/?list-type=2&delimiter=/',30,1) or b''; print(b,re.findall(r'<Prefix>([^<]+)</Prefix>',raw.decode())[:20])
raw=get('https://registry.opendata.aws/index.yaml',30,1); print(len(raw or b''))

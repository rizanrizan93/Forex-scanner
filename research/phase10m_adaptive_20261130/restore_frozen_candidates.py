"""Restore exact locked research tapes/profile bytes from frozen parent transfer; stdlib only."""
import base64,copy,gzip,hashlib,json,pathlib,re,struct,sys,zlib
ROOT=pathlib.Path(__file__).resolve().parents[2]
D=pathlib.Path(__file__).resolve().parent
L=json.loads((D/'FREEZE_LOCK.json').read_text())
out=pathlib.Path(sys.argv[1] if len(sys.argv)>1 else 'phase10m_restored')
out.mkdir(parents=True,exist_ok=True)
sha=lambda b:hashlib.sha256(b).hexdigest()
files={}
for m in re.finditer(r'^FILE (\S+) ([a-f0-9]{64})\n([\s\S]*?)\nEND$',(ROOT/L['base_tape_transfer']).read_text(),re.M):
    raw=base64.b64decode(m[3]);assert sha(raw)==m[2],m[1];files[m[1]]=raw
p=L['base_profile'];p['Seed']['HandoffEquity']=float(p['Seed']['HandoffEquity'])
mods={m['Id']:m for m in p['Seed']['Modules']}
base=[]
for s in range(2):
    raw=gzip.decompress(files[f'native_seed/base8400_symbol{s}.bin.gz'])
    assert len(raw)%40==0
    records=[raw[i:i+40] for i in range(0,len(raw),40) if struct.unpack_from('<i',raw,i+20)[0]>>8 in mods]
    assert sha(b''.join(records))==L['base_hashes'][s]
    base.append(records);(out/f'base8952_symbol{s}.bin').write_bytes(b''.join(records))
codes={}
for bid,d in L['candidates'].items():
    q=copy.deepcopy(p);q['Id']=d['id'];q['Seed'].update(Base=int(bid),GuardStart=d['guard'][0],GuardFactor=d['guard'][1],EntrySizingBuffer=d['guard'][2])
    q['Seed']['Modules']=[dict(mods[(i-1)//4+1],Id=i,Risk=(i-1)%4) for i in d['modules']]
    profile=json.dumps([q],indent=2).encode();assert sha(profile)==d['profile_sha256'],(bid,sha(profile))
    folder=out/bid;folder.mkdir(exist_ok=True);(folder/'profiles.json').write_bytes(profile)
    for s,(n,h,*payload) in enumerate(d['tape']):
        r=zlib.decompress(base64.b64decode(payload[0])) if payload else bytes(min(x,d['risk_code_max']) for x in codes[str(d['derived_from']),s])
        codes[bid,s]=r;assert len(r)==len(base[s])
        rows=[]
        for row,k in zip(base[s],r):
            if not k:continue
            old=struct.unpack_from('<i',row,20)[0];mid=((old>>8)-1)*4+k
            rows.append(row[:20]+struct.pack('<i',(old&255)+(mid<<8))+row[24:])
        raw=b''.join(rows);assert len(rows)==n and sha(raw)==h,(bid,s,sha(raw))
        (out/f'base{bid}_symbol{s}.bin').write_bytes(raw)
    print('VERIFIED',bid,'profile and both tapes',flush=True)

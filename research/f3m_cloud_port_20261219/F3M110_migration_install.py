#!/usr/bin/env python3
"""Atomic, sidecar-only installation of a native-verified idle migration checkpoint."""
import base64,hashlib,importlib.util,json,os,sqlite3,time,uuid
from pathlib import Path
DB=Path('/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3')
MODULE=Path('/opt/rizan-f3m/research/f3m_a9/portfolio_bridge/checkpoint_store.py')
STREAM='F3M106_Yes_V4'
HEAD=1711387
SHA='4d99fa9470fc2cd2d576ea12903717ef9f90920dc689694a7443e7533a16f973'
SCHEMA=hashlib.sha256(b'F3M110-RC2:observed-primary:coordinator-v2:composite-v1:funding-v1:journal-v4:nan-sentinel').hexdigest()
def require(ok,code):
    if not ok:raise RuntimeError(code)
def ram():
    with open('/proc/meminfo') as f:
        for line in f:
            if line.startswith('MemAvailable:'):return int(line.split()[1])//1024
    raise RuntimeError('RAM_UNKNOWN')
def idle(db):
    leases=list(db.execute('SELECT key,expires_at FROM bridge_leases WHERE key LIKE ? LIMIT 13',('F3M:%:PORTFOLIO',)))
    require(0<len(leases)<=12 and not any(exp>time.time() for _,exp in leases),'LEASE_NOT_IDLE')
    found=[]
    for key,_ in leases:
        row=db.execute('SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1',(key,STREAM)).fetchone()
        if row:found.append((key,row[0]))
    require(len(found)==1 and found[0][1]==HEAD,'HEAD_CHANGED')
    key=found[0][0]; state=None; claims=results=0; saw=False
    for _,raw in db.execute('SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 2048',(key,STREAM)):
        r=json.loads(raw);k,d=r['Kind'],r['Data']
        if not saw and k=='Claim':claims+=1
        if not saw and k=='Result':results+=1
        if k=='Event':saw=True
        if state is None and k in ('Event','Result') and isinstance(d.get('State'),dict):state=d['State']
        if saw and state is not None:break
    require(saw and state is not None and claims==results and state.get('Positions')==[] and state.get('Foreign') is False and state.get('Margin')==0 and state.get('Balance')==state.get('Equity'),'BROKER_NOT_FLAT_IDLE')
    return key

def main():
    os.nice(19)
    require(ram()>=256 and DB.is_file() and not DB.is_symlink() and MODULE.is_file() and not MODULE.is_symlink(),'PREFLIGHT')
    require(hashlib.sha256(MODULE.read_bytes()).hexdigest()==SHA,'SIDECAR_CHANGED')
    spec=importlib.util.spec_from_file_location('f3m_checkpoint_migration',MODULE);cp=importlib.util.module_from_spec(spec);spec.loader.exec_module(cp)
    class Verify(cp.CheckpointStore):
        def __init__(self,db):self.db=db
    m=json.loads(base64.b64decode(F3M110_META_B64,validate=True));payload=base64.b64decode(F3M110_PAYLOAD_B64,validate=True)
    require(m['head']==HEAD and type(m['sequence']) is int and 0<m['sequence']<HEAD and m['schema_id']==SCHEMA and cp.hex64(m['digest']),'MANIFEST_INVALID')
    size=len(payload);seq=m['sequence'];digest=m['digest']
    require(0<size<=cp.MAX_BYTES and size==m['size'] and hashlib.sha256(payload).hexdigest()==m['sha'],'PAYLOAD_INVALID')
    boundary,observed=cp.clock7(m['boundary']),cp.clock7(m['observed']);deadline=time.monotonic()+240
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON');db.execute('PRAGMA cache_size=-1024');db.set_progress_handler(lambda:int(time.monotonic()>=deadline),5000)
        key=idle(db);require(Verify(db)._ck_closed_group(key,STREAM,seq)==(boundary,observed),'CERTIFICATE_MISMATCH')
        cursor=0;d=cp.ZERO
        for n,raw in db.execute('SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? AND sequence<=? ORDER BY sequence',(key,STREAM,seq)):
            require(n==cursor+1,'PREFIX_GAP');d=cp.next_hash(d,n,raw);cursor=n
            if n%4096==0:require(time.monotonic()<deadline and ram()>=256,'PREFIX_CAPACITY')
        require(cursor==seq and d==digest,'PREFIX_DIGEST_MISMATCH')
    upload=uuid.uuid4().hex;parts=(size+cp.MAX_CHUNK-1)//cp.MAX_CHUNK
    with sqlite3.connect(DB,timeout=3) as db:
        db.execute('BEGIN IMMEDIATE');require(idle(db)==key,'LIVE_HEAD_CHANGED')
        for table in ('f3m_checkpoint_scan','f3m_checkpoint_meta','f3m_checkpoint_parts'):
            require(db.execute('SELECT 1 FROM '+table+' WHERE key=? AND stream=? LIMIT 1',(key,STREAM)).fetchone() is None,'SIDECAR_ALREADY_POPULATED')
        require(Verify(db)._ck_closed_group(key,STREAM,seq)==(boundary,observed),'CERTIFICATE_CHANGED')
        db.execute('INSERT INTO f3m_checkpoint_scan VALUES(?,?,?,?)',(key,STREAM,seq,digest))
        db.execute('INSERT INTO f3m_checkpoint_meta VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)',(key,STREAM,upload,'migration',seq,digest,boundary,observed,SCHEMA,size,m['sha'],parts,1))
        for p in range(parts):db.execute('INSERT INTO f3m_checkpoint_parts VALUES(?,?,?,?,?)',(key,STREAM,upload,p,payload[p*cp.MAX_CHUNK:(p+1)*cp.MAX_CHUNK]))
        require(idle(db)==key,'LIVE_HEAD_CHANGED')
    print('F3M110_MIGRATION_INSTALL '+json.dumps({'status':'PUBLISHED_VERIFIED_IDLE_CHECKPOINT','head':HEAD,'checkpointSequence':seq,'checkpointBytes':size,'suffixRows':HEAD-seq,'ramAvailableMiB':ram(),'journalChanged':False,'brokerOrdersSent':0}))
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('F3M110_MIGRATION_INSTALL '+json.dumps({'status':'NOT_VERIFIED','error':str(e) if type(e) is RuntimeError and str(e).isupper() else type(e).__name__}));raise SystemExit(1)

#!/usr/bin/env python3
"""Owner-approved one-time migration from the sealed idle bridge backup.
Financial receipt data travels only in the private SSH stream to an ephemeral
runner, never to logs/artifacts. No broker access or journal mutation.
"""
import gzip,json,sqlite3,sys,time,os,hashlib,struct,re
from pathlib import Path

DB=Path('/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3')
STREAM='F3M106_Yes_V4'
BATCH=64
MAX_ROWS=2_000_000
MAX_SECONDS=420
EXPECTED_HEAD=1711387
BACKUPS=Path("/var/backups/rizan-f3m-release")
MIN_AVAILABLE_BYTES=256*1024*1024

def fields(x,names):
    if x is None:return None
    if not isinstance(x,dict):raise ValueError('unexpected object')
    return {name:x[name] for name in names.split() if name in x}

def quote(q):return fields(q,'Symbol At Bid Ask')
def row(r):return fields(r,'At Open High Low Close Spread Roll BuyOk SellOk')
def frame(f):
    out=fields(f,'At')
    if out is not None:
        for s in ('Eur','Xau','Btc'):
            if s in f:out[s]=row(f[s])
    return out
def snapshot(s):
    out=fields(s,'ProducedUtc CoverageFromUtc CoverageToUtc ForexFactoryOk BlsOk')
    if out is not None:
        for k in ('Dgs10','Dfii10'):
            if k in s:out[k]=fields(s[k],'Delta AvailableUtc')
        if 'Events' in s:out['Events']=[fields(n,'AtUtc Category') for n in s['Events']]
    return out
def position(p):
    return fields(p,'Id EntryTime EntryPrice SymbolName Label Comment VolumeInUnits TradeType StopLoss TakeProfit Commissions Swap NetProfit')
def history(h):
    return fields(h,'EntryTime ClosingTime GrossProfit ExitCommission ExitPrice SymbolName Comment Label PositionId EntryPrice VolumeInUnits TradeType Commissions Swap NetProfit')
def flow(f):
    return fields(f,'Id At Amount BalanceAfter EquityAfter')
def state(s):
    out=fields(s,'Balance Equity Margin Foreign Observed EquityPeak MaximumDrawdown StopOutLevel')
    if out is not None:
        for k,fun in (('Positions',position),('Closed',history),('Quotes',quote),('CashFlows',flow)):
            if k in s:out[k]=None if s[k] is None else [fun(item) for item in s[k]]
    return out
def header(h):
    out=fields(h,'Version Key Order Symbols Birth InitialBalance WarmStart Build')
    out['Account']=h['Account'] # private manifest only; never log
    out['Contracts']=[fields(c,'PipSize PipValue TickSize Minimum Maximum Step LongRatio ShortRatio Leverage') for c in h['Contracts']]
    if 'Funding' in h:out['Funding']=fields(h['Funding'],'Balance Equity TransactionIds Observed')
    return out

def clean(kind,d):
    if kind=='Header':return header(d)
    if kind=='Warm':return {}
    if kind=='Bootstrap':return fields(d,'Symbol Count Gzip')
    if kind=='Ready':return fields(d,'Certified')
    if kind=='Claim':return fields(d,'Request')
    if kind=='Result':
        out=fields(d,'Success Error Request')
        if 'Position' in d:out['Position']=position(d['Position'])
        if 'State' in d:out['State']=state(d['State'])
        return out
    if kind=='PaperReceipt':
        out=fields(d,'Wallet Due Part Last')
        out['Frames']=[{'Observed':f['Observed'],'Quotes':[quote(q) for q in f['Quotes']]} for f in d['Frames']]
        return out
    if kind=='Event':
        out=fields(d,'Kind Minute Observed Symbol Bid Ask EquityPeak MaximumDrawdown')
        if 'Frame' in d:out['Frame']=frame(d['Frame'])
        if 'Snapshot' in d:out['Snapshot']=snapshot(d['Snapshot'])
        if 'State' in d:out['State']=state(d['State'])
        return out
    raise ValueError('unsupported journal record kind')

def capacity_guard():
    available=None
    for line in Path('/proc/meminfo').read_text().splitlines():
        if line.startswith('MemAvailable:'):
            available=int(line.split()[1])*1024;break
    if available is None or available<MIN_AVAILABLE_BYTES:
        raise RuntimeError('export RAM floor')

def clock7(value):
    if not isinstance(value,str):raise ValueError("CLOCK_MISSING")
    m=re.fullmatch(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})(?:\.(\d{1,7}))?(?:Z|\+00:00)",value)
    if m is None:raise ValueError("CLOCK_FORMAT")
    return m[1]+"."+(m[2] or "").ljust(7,"0")+"Z"

def idle_key(db):
    keys=[]
    leases=list(db.execute("SELECT key,expires_at FROM bridge_leases WHERE key LIKE ? LIMIT 13",("F3M:%:PORTFOLIO",)))
    if not leases or len(leases)>12 or any(exp>time.time() for _,exp in leases):raise RuntimeError("LEASE_NOT_IDLE")
    for key,_ in leases:
        head=db.execute("SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1",(key,STREAM)).fetchone()
        if head:keys.append((key,head[0]))
    if len(keys)!=1 or keys[0][1]!=EXPECTED_HEAD:raise RuntimeError("HEAD_OR_STREAM_CHANGED")
    return keys[0]

def choose_cut(db,key,head):
    # Following Event certifies group boundary; require exact RC1 dual-clock
    # contract. Reject groups containing observations after the Close event,
    # rather than silently moving their time or relaxing the native validator.
    next_event=head+1
    receipt_times=[]
    closes=late=0
    for seq,raw in db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 200000",(key,STREAM)):
        r=json.loads(raw);kind,d=r["Kind"],r["Data"]
        if kind=="Event":
            if d.get("Kind")=="Close" and next_event<=head:
                closes+=1
                observed=clock7(d["Observed"])
                state=d.get("State")
                state_at=clock7(state["Observed"]) if isinstance(state,dict) else None
                if state_at is not None and state_at<=observed and all(t<=observed for t in receipt_times):
                    return next_event-1,observed,closes,late
                late+=1
            next_event=seq;receipt_times=[]
        elif kind=="Result":
            state=d.get("State")
            if isinstance(state,dict):receipt_times.append(clock7(state["Observed"]))
        elif kind=="PaperReceipt":
            receipt_times.extend(clock7(f["Observed"]) for f in d.get("Frames",[]))
    # Only aggregate diagnostic, no private rows or exact financial identifiers.
    print(f"F3M110_MIGRATION_CUT_UNVERIFIED closes_checked={closes} later_observation_groups={late}",file=sys.stderr)
    raise RuntimeError("NO_CAUSAL_CLOSE_CUT")

def produce(db_path,output):
    capacity_guard()
    deadline=time.monotonic()+MAX_SECONDS
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=2) as live:
        live.execute('PRAGMA query_only=ON')
        live_key,live_head=idle_key(live)
    with sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True,timeout=2) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA cache_size=-1024')
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),5000)
        key,head=idle_key(db)
        if key!=live_key or head!=live_head or not 1<=head<=MAX_ROWS:raise RuntimeError("BACKUP_HEAD_CHANGED")
        target,observed,closes,late=choose_cut(db,key,head)
        output.write((json.dumps({"Migration":{"Head":head,"Target":target,"Observed":observed}},separators=(',',':'))+'\n').encode())
        sequence=0;digest=bytes(32)
        while sequence<head:
            if time.monotonic()>=deadline:raise TimeoutError
            if sequence%(BATCH*64)==0:capacity_guard()
            rows=db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? AND sequence>? AND sequence<=? ORDER BY sequence LIMIT ?",(key,STREAM,sequence,head,BATCH)).fetchall()
            if not rows:raise ValueError('prefix unexpectedly missing')
            for seq,raw in rows:
                if seq!=sequence+1:raise ValueError('prefix not contiguous')
                if seq<=target:
                    payload=raw.encode("utf-8")
                    digest=hashlib.sha256(digest+struct.pack(">QI",seq,len(payload))+payload).digest()
                j=json.loads(raw);kind=j['Kind'];data=clean(kind,j['Data'])
                record={'Sequence':seq,'Kind':kind,'Data':data}
                if seq==target:record['PrefixDigest']=digest.hex()
                output.write((json.dumps(record,separators=(',',':'),allow_nan=False)+'\n').encode())
                sequence=seq
            time.sleep(.002)
        if sequence!=head:raise ValueError('incomplete cutoff')
    with sqlite3.connect(DB.as_uri()+'?mode=ro',uri=True,timeout=2) as live:
        if idle_key(live)!=(live_key,live_head):raise RuntimeError("LIVE_HEAD_CHANGED")
    print(f"F3M110_MIGRATION_EXPORT_PASS head={head} target={target} closes_checked={closes} later_observation_groups={late}",file=sys.stderr)

if __name__=='__main__':
    try:
        os.nice(19)
        backups=sorted(BACKUPS.glob("durable-checkpoint-*/f3m-portfolios.sqlite3"),reverse=True)
        if not backups or backups[0].is_symlink() or not backups[0].is_file():raise RuntimeError("BACKUP_MISSING")
        with gzip.GzipFile(fileobj=sys.stdout.buffer,mode='wb',compresslevel=1,mtime=0) as out:
            produce(backups[0],out)
    except Exception as e:
        print('F3M110_MIGRATION_EXPORT_FAILED '+type(e).__name__,file=sys.stderr)
        sys.exit(1)

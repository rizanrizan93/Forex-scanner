#!/usr/bin/env python3
"""One-time, owner-authorized export of a fixed F3M journal prefix.
Run at low priority on the source host; write only an allowlisted gzip
stream to the isolated runner. No account lease, no broker/API client,
no database mutation, no raw log output. Header account is anonymized.
Financial IDs/labels required for native equality are passed only to the
ephemeral comparator and MUST NOT be printed, committed or uploaded.
"""
import gzip,json,sqlite3,sys,time,os
from pathlib import Path

DB=Path('/var/lib/rizan-f3m-bridge/f3m-portfolios.sqlite3')
STREAM='F3M106_Yes_V4'
BATCH=128
MAX_ROWS=1_000_000
MAX_SECONDS=180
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
    out['Account']=0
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

def produce(db_path,output):
    capacity_guard()
    deadline=time.monotonic()+MAX_SECONDS
    with sqlite3.connect(db_path.as_uri()+'?mode=ro',uri=True,timeout=2) as db:
        db.execute('PRAGMA query_only=ON')
        db.execute('PRAGMA cache_size=-1024')
        db.set_progress_handler(lambda:int(time.monotonic()>=deadline),5000)
        # Exact active lease key, not arbitrary account selection.
        keys=[]
        for (key,) in db.execute("SELECT key FROM bridge_leases WHERE key LIKE ? AND expires_at>? LIMIT 12",('F3M:%:PORTFOLIO',time.time())):
            head=db.execute("SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1",(key,STREAM)).fetchone()
            if head:keys.append((key,head[0]))
        if len(keys)!=1:raise ValueError('no unique active stream')
        key,head=keys[0]
        if not 1<=head<=MAX_ROWS:raise ValueError('prefix outside safety cap')
        sequence=0
        # Each indexed batch ends promptly, permitting live WAL checkpoints.
        while sequence<head:
            if time.monotonic()>=deadline:raise TimeoutError
            if sequence%(BATCH*64)==0:capacity_guard()
            rows=db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? AND sequence>? AND sequence<=? ORDER BY sequence LIMIT ?",(key,STREAM,sequence,head,BATCH)).fetchall()
            if not rows:raise ValueError('prefix unexpectedly missing')
            for seq,raw in rows:
                if seq!=sequence+1:raise ValueError('prefix not contiguous')
                j=json.loads(raw);kind=j['Kind'];data=clean(kind,j['Data'])
                output.write((json.dumps({'Sequence':seq,'Kind':kind,'Data':data},separators=(',',':'),allow_nan=False)+'\n').encode())
                sequence=seq
            # Yield between batches; nice/ionice is also imposed by the workflow.
            time.sleep(.005)
        if sequence!=head:raise ValueError('incomplete cutoff')

if __name__=='__main__':
    try:
        os.nice(19)  # Exporter process only; never touch the bridge priority.
        with gzip.GzipFile(fileobj=sys.stdout.buffer,mode='wb',compresslevel=1,mtime=0) as out:
            produce(DB,out)
    except Exception as e:
        # Never print key, payload, exception message or any raw record.
        print('F3M_COMPARATOR_EXPORT_FAILED '+type(e).__name__,file=sys.stderr)
        sys.exit(1)

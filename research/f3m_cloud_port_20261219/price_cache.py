"""Checksum-locked research M1 bootstrap pages. Never contains account state."""
import base64
import csv
from datetime import datetime,timezone
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3

EXPECTED={'EURUSD':'e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865',
          'XAUUSD':'be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e',
          'BTCUSD':'1a789e0f8f461addc40bb03adf57eb387d55492816548f28db0160786941caeb'}
FILES={'EURUSD':'eur.csv','XAUUSD':'xau.csv','BTCUSD':'btc.csv'}
START=27875520 # 2023-01-01 UTC in minutes
END=int(datetime(2026,10,9,20,59,tzinfo=timezone.utc).timestamp()//60)
PAGE=8192

def encoded(rows):
    return gzip.compress(json.dumps(rows,separators=(',',':'),allow_nan=False).encode(),compresslevel=6,mtime=0)

def build(source,target):
    source=Path(source);target=Path(target)
    if target.exists():raise ValueError('PRICE_CACHE_TARGET_EXISTS')
    db=sqlite3.connect(target)
    db.execute('CREATE TABLE pages(symbol TEXT,seq INTEGER,first INTEGER,last INTEGER,count INTEGER,payload BLOB,PRIMARY KEY(symbol,seq)) WITHOUT ROWID')
    db.execute('CREATE INDEX page_times ON pages(symbol,last)')
    db.execute('CREATE TABLE metadata(name TEXT PRIMARY KEY,value TEXT)')
    manifest={'schema':1,'source_kind':'frozen_research_m1','from':START,'through':END,'symbols':{}}
    try:
        for symbol,name in FILES.items():
            path=source/name
            with path.open('rb') as stream:digest=hashlib.file_digest(stream,'sha256').hexdigest()
            if digest!=EXPECTED[symbol]:raise ValueError('FROZEN_PRICE_DIGEST_'+symbol)
            seq=total=0;rows=[];previous=None;first=None;last=None
            def flush():
                nonlocal seq
                if not rows:return
                db.execute('INSERT INTO pages VALUES(?,?,?,?,?,?)',(symbol,seq,rows[0][0],rows[-1][0],len(rows),encoded(rows)))
                seq+=1;rows.clear()
            with path.open(newline='') as stream:
                for raw in csv.DictReader(stream):
                    text=raw['timestamp']
                    if text[:4]<'2023':continue
                    at=datetime.fromisoformat(text)
                    # The checksum-locked BTC source declares UTC by contract but
                    # serializes naive timestamps, matching Data.Load AssumeUTC.
                    if at.tzinfo is None and symbol=='BTCUSD':at=at.replace(tzinfo=timezone.utc)
                    if at.utcoffset() is None or at.utcoffset().total_seconds()!=0 or at.second or at.microsecond:raise ValueError('PRICE_CACHE_UTC_MINUTE')
                    t=int(at.timestamp()//60)
                    if t>=END:break
                    if t<START:continue
                    if previous is not None and t<=previous:raise ValueError('PRICE_CACHE_CHRONOLOGY')
                    values=[float(raw[k]) for k in ['open','high','low','close']]+[float(raw.get('spread',.00001 if symbol=='EURUSD' else 0))]
                    o,h,l,c,s=values
                    if not all(math.isfinite(x) for x in values) or l<=0 or l>min(o,c) or h<max(o,c) or s<0:raise ValueError('PRICE_CACHE_OHLC')
                    r=int(raw.get('roll',0));b=int(raw.get('buy_ok',0));a=int(raw.get('sell_ok',0))
                    if b not in (0,1) or a not in (0,1):raise ValueError('PRICE_CACHE_FLAGS')
                    rows.append([t,o,h,l,c,s,r,bool(b),bool(a)])
                    first=t if first is None else first;last=t;previous=t;total+=1
                    if len(rows)==PAGE:flush()
            flush();db.commit()
            if first is None or first>START+7*1440 or last<END-7*1440:raise ValueError('PRICE_CACHE_COVERAGE_'+symbol)
            manifest['symbols'][symbol]={'first':first,'last':last,'rows':total,'pages':seq,'sha256':digest}
            print('F3M_PRICE_CACHE_SYMBOL '+json.dumps({'symbol':symbol,'rows':total,'pages':seq}),flush=True)
        identity=json.dumps(manifest,sort_keys=True,separators=(',',':')).encode()
        manifest['dataset_id']=hashlib.sha256(identity).hexdigest()
        db.execute('INSERT INTO metadata VALUES(?,?)',('manifest',json.dumps(manifest,separators=(',',':'))));db.commit()
    except BaseException:
        db.close();target.unlink(missing_ok=True);raise
    db.close()
    return manifest

class PriceCache:
    def __init__(self,path):self.path=Path(path)
    def connect(self):return sqlite3.connect(self.path.resolve().as_uri()+'?mode=ro',uri=True)
    def manifest(self):
        if not self.path.is_file():return {'ready':False,'reason':'PRICE_CACHE_NOT_INSTALLED'}
        with self.connect() as db:
            value=json.loads(db.execute("SELECT value FROM metadata WHERE name='manifest'").fetchone()[0])
        if value['source_kind']!='frozen_research_m1' or {s:v['sha256'] for s,v in value['symbols'].items()}!=EXPECTED:raise ValueError('PRICE_CACHE_SOURCE_IDENTITY')
        return {'ready':True,**value}
    def query(self,symbol,start,end,dataset):
        manifest=self.manifest()
        if not manifest['ready']:return manifest
        if symbol not in EXPECTED or dataset!=manifest['dataset_id']:raise ValueError('PRICE_CACHE_IDENTITY')
        if type(start) is not int or type(end) is not int or not manifest['from']<=start<end<=manifest['through']:raise ValueError('PRICE_CACHE_RANGE')
        with self.connect() as db:
            record=db.execute('SELECT first,last,count,payload FROM pages WHERE symbol=? AND last>=? ORDER BY last LIMIT 1',(symbol,start)).fetchone()
        rows=[]
        if record:
            rows=[row for row in json.loads(gzip.decompress(record[3])) if start<=row[0]<end]
        # If the remaining interval is a closed market, a terminal empty page is
        # explicit. No synthetic candles or forward-filled prices are generated.
        next_cursor=rows[-1][0]+1 if rows else end
        return {'ready':True,'dataset_id':dataset,'symbol':symbol,'start':start,'end':end,'next':next_cursor,
                'count':len(rows),'encoding':'gzip-base64','payload':base64.b64encode(encoded(rows)).decode()}

if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--source',required=True);parser.add_argument('--output',required=True)
    args=parser.parse_args();print(json.dumps(build(args.source,args.output),indent=2))

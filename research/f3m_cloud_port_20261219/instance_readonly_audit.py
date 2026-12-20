"""Observe an existing F3M service/SQLite journal without acquiring a lease."""
import gzip,json,sqlite3,subprocess,time
from pathlib import Path
from datetime import datetime,timezone
ROOT=Path('/var/lib/rizan-f3m-bridge')

def utc(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
def command(*args):
    result=subprocess.run(args,capture_output=True,text=True,timeout=8)
    return result.stdout.strip()[:400] if result.returncode==0 else 'unavailable'
def snapshot(root=ROOT):
    now=time.time();result={'utc':utc(now),'observer':'read_only_no_account_lease','service':command('systemctl','show','rizan-f3m-bridge.service','--property=ActiveState,SubState,MemoryCurrent','--no-pager')}
    cache=root/'frozen-price-cache.sqlite3'
    result['price_cache_installed']=cache.is_file()
    if cache.is_file():
        result['price_cache_bytes']=cache.stat().st_size
        with sqlite3.connect(cache.as_uri()+'?mode=ro',uri=True,timeout=2) as data:
            manifest=json.loads(data.execute("SELECT value FROM metadata WHERE name='manifest'").fetchone()[0])
        result['price_cache_manifest']=manifest
    incoming=[]
    for folder in Path('/tmp').glob('f3m-preload.*/source/research/f3m_cloud_port_20261219/encrypted_price_cache'):
        parts=list(folder.glob('part*.bin'))
        incoming.append({'parts':len(parts),'bytes':sum(p.stat().st_size for p in parts)})
    result['price_cache_incoming']=incoming
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():result['db']='not_found';return result
    result['db_bytes']=p.stat().st_size;result['wal_bytes']=p.with_name(p.name+'-wal').stat().st_size if p.with_name(p.name+'-wal').exists() else 0
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2) as db:
        db.execute('PRAGMA query_only=ON')
        result['leases']=[{'account_suffix':k.split(':')[1][-4:],'active_by_ttl':expire>now,'last_touch_age_seconds':round(now-touched,1),'expires_in_seconds':round(expire-now,1)} for k,expire,touched in db.execute('SELECT key,expires_at,touched_at FROM bridge_leases WHERE key LIKE ? LIMIT 12',('F3M:%:PORTFOLIO',))]
        production=[]
        for key,stream,head,count in db.execute("SELECT key,stream,MAX(sequence),COUNT(*) FROM f3m_replay_journal WHERE stream GLOB '*_V4' GROUP BY key,stream LIMIT 12"):
            addr=(key,stream)
            latest=db.execute('SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1',addr).fetchone()
            kinds=dict(db.execute("SELECT json_extract(payload,'$.Kind'),COUNT(*) FROM f3m_replay_journal WHERE key=? AND stream=? GROUP BY 1",addr))
            row={'account_suffix':key.split(':')[1][-4:],'stream':stream,'head':head,'records':count,'kinds':kinds,'latest_kind':json.loads(latest[1]).get('Kind')}
            header=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Header' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
            if header:
                h=json.loads(header[0])['Data'];row['header']={k:h.get(k) for k in ['Version','Order','Symbols','Birth','WarmStart','Build']}
            row['bootstrap_rows']=[{'symbol_index':sid,'rows':total} for sid,total in db.execute("SELECT json_extract(payload,'$.Data.Symbol'),SUM(json_extract(payload,'$.Data.Count')) FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Bootstrap' GROUP BY 1",addr)]
            ready=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Ready' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
            row['bootstrap_ready_recorded']=bool(ready)
            if ready:row['bootstrap_certified']=json.loads(ready[0])['Data'].get('Certified')
            event=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Event' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
            if event:
                e=json.loads(event[0])['Data'];row['latest_event']={k:e.get(k) for k in ['Kind','Minute','Observed']}
            opened=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Event' AND json_extract(payload,'$.Data.Kind')='Open' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
            if opened:
                e=json.loads(opened[0])['Data'];frame=e.get('Frame') or {};m=e.get('Snapshot') or {}
                row['latest_open']={'minute':e.get('Minute'),'assets_present':[k for k in ['Eur','Xau','Btc'] if frame.get(k) is not None],'macro_snapshot_present':bool(m),'macro_produced':m.get('ProducedUtc'),'FF':m.get('ForexFactoryOk'),'BLS':m.get('BlsOk')}
            progress=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_extract(payload,'$.Kind')='Warm' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
            if progress:
                value=json.loads(progress[0])['Data']
                row['startup_progress']={name:value.get(name) for name in ['Stage','Observed','Symbol','Bars','First','Requested','ManagedMb']}
            row['broker_claims_recorded']=kinds.get('Claim',0);row['broker_results_recorded']=kinds.get('Result',0)
            production.append(row)
        result['production_journals']=production
    tail=root/'f3m-admission-tail.json.gz'
    if tail.exists():
        t=json.loads(gzip.decompress(tail.read_bytes()));head=t['through']*60
        result['historical_metadata']={'certified_through_utc':utc(head),'age_seconds':round(now-head,1),'append_only_tail':True}
    return result


def capacity_snapshot(root=ROOT):
    """Read-only host capacity; no processes or configuration are modified."""
    import os
    import shutil
    info={}
    for line in Path('/proc/meminfo').read_text().splitlines():
        name,_,value=line.partition(':')
        if name in ('MemTotal','MemAvailable','MemFree','SwapTotal','SwapFree','Cached'):
            info[name]=int(value.split()[0])*1024
    disk=shutil.disk_usage(root if root.is_dir() else '/')
    load=os.getloadavg()
    limits=command('systemctl','show','rizan-f3m-bridge.service','--property=MemoryCurrent,MemoryMax,CPUQuotaPerSecUSec,TasksCurrent','--no-pager')
    return {'logical_cpus':os.cpu_count(),'load_1_5_15':list(load),'memory_bytes':info,
            'disk_bytes':{'total':disk.total,'used':disk.used,'free':disk.free},
            'bridge_cgroup':limits}


def trading_inventory():
    """Only unit names, CPU/memory counters and process names; no command arguments."""
    rows=[]
    units=subprocess.run(['systemctl','list-units','--all','--type=service','--no-legend','--plain','--no-pager'],capture_output=True,text=True,timeout=8)
    import re
    for line in units.stdout.splitlines():
        parts=line.split()
        if not parts:continue
        unit=parts[0]
        if not re.search(r'rizan|forex|ctrader|cbot|spotware|trading|dukascopy|turso|streamlit|f3m',unit,re.I):continue
        info=command('systemctl','show',unit,'--property=Id,ActiveState,SubState,UnitFileState,MainPID,MemoryCurrent,Requires,Wants,PartOf,TriggeredBy,Triggers','--no-pager')
        rows.append(info)
    procs=[]
    from pathlib import Path
    for folder in Path('/proc').iterdir():
        if not folder.name.isdigit():continue
        try:
            comm=(folder/'comm').read_text().strip()
            cg=(folder/'cgroup').read_text()
            if re.search(r'rizan|forex|ctrader|cbot|spotware|trading|dukascopy|streamlit|dotnet',comm+' '+cg,re.I):
                status=(folder/'status').read_text().splitlines()
                rss=next((x for x in status if x.startswith('VmRSS:')),'')
                procs.append({'pid':int(folder.name),'name':comm,'service':cg.strip().split('/')[-1],'rss':rss})
        except (OSError,PermissionError):pass
    return {'units':rows,'processes':procs}


def f3m105_financial_readiness(root=ROOT):
    """Inspect only the active F3M105 journal; no broker API calls or order actions."""
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():return {}
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON')
        row=db.execute("SELECT key,payload FROM f3m_replay_journal WHERE stream='F3M105_Yes_V4' AND json_extract(payload,'$.Kind')='Header' ORDER BY sequence DESC LIMIT 1").fetchone()
        if not row:return {}
        key,raw=row;h=json.loads(raw)['Data']
        result={'initial_balance_recorded':h.get('InitialBalance'),'birth':h.get('Birth'),
                'contracts':[{k:c.get(k) for k in ['PipSize','PipValue','TickSize','Minimum','Maximum','Step','LongRatio','ShortRatio','Leverage']} for c in h.get('Contracts',[])],
                'symbols':h.get('Symbols'),'order':h.get('Order')}
        addr=(key,'F3M105_Yes_V4')
        state=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_type(payload,'$.Data.State')='object' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
        if state:
            d=json.loads(state[0])['Data'];b=d['State']
            result['latest_observed_broker_state']={k:b.get(k) for k in ['Balance','Equity','Margin','Observed','Foreign','EquityPeak','MaximumDrawdown']}
            result['latest_observed_broker_state']['position_count']=len(b.get('Positions') or [])
            result['latest_observed_quotes']=[{k:q.get(k) for k in ['Symbol','At','Bid','Ask']} for q in b.get('Quotes') or []]
        return result

def f3m106_financial_readiness(root=ROOT):
    """Inspect only the active F3M106 journal; no broker API calls or order actions."""
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():return {}
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON')
        row=db.execute("SELECT key,payload FROM f3m_replay_journal WHERE stream='F3M106_Yes_V4' AND json_extract(payload,'$.Kind')='Header' ORDER BY sequence DESC LIMIT 1").fetchone()
        if not row:return {}
        key,raw=row;h=json.loads(raw)['Data']
        result={'initial_balance_recorded':h.get('InitialBalance'),'birth':h.get('Birth'),
                'contracts':[{k:c.get(k) for k in ['PipSize','PipValue','TickSize','Minimum','Maximum','Step','LongRatio','ShortRatio','Leverage']} for c in h.get('Contracts',[])],
                'symbols':h.get('Symbols'),'order':h.get('Order')}
        addr=(key,'F3M106_Yes_V4')
        state=db.execute("SELECT payload FROM f3m_replay_journal WHERE key=? AND stream=? AND json_type(payload,'$.Data.State')='object' ORDER BY sequence DESC LIMIT 1",addr).fetchone()
        if state:
            d=json.loads(state[0])['Data'];b=d['State']
            result['latest_observed_broker_state']={k:b.get(k) for k in ['Balance','Equity','Margin','Observed','Foreign','EquityPeak','MaximumDrawdown','StopOutLevel']}
            result['latest_observed_broker_state']['position_count']=len(b.get('Positions') or [])
            result['cash_flow_receipts_in_latest_state']=len(b.get('CashFlows') or [])
        return result


def bridge_fault_summary():
    """Allowlisted journal diagnostics only; never emit raw log messages or connection details."""
    import re
    from collections import Counter
    args=['journalctl','-u','rizan-f3m-bridge.service','--since','2 hours ago','-n','2000','-o','json','--no-pager']
    run=subprocess.run(args,capture_output=True,text=True,timeout=10)
    counts=Counter();events=[];total=0
    patterns={'lease_expired':r'LEASE_EXPIRED|lease expired','lease_busy':r'LEASE_BUSY|lease busy',
              'timeout':r'TimeoutError|timed out|timeout','websocket_closed':r'ConnectionClosed|websocket.*clos|connection.*clos|disconnect',
              'exception':r'Traceback|exception|error','service_restart':r'Stopped|Started|Stopping|Starting|Main process exited',
              'oom':r'out of memory|oom-kill|Killed process'}
    for line in run.stdout.splitlines():
        try:row=json.loads(line)
        except (ValueError,TypeError):continue
        total+=1;msg=str(row.get('MESSAGE',''));cats=[k for k,p in patterns.items() if re.search(p,msg,re.I)]
        for k in cats:counts[k]+=1
        if cats:
            try:when=utc(int(row['__REALTIME_TIMESTAMP'])/1e6)
            except (KeyError,ValueError,TypeError):when=None
            events.append({'utc':when,'categories':cats})
    return {'window_hours':2,'command_exit':run.returncode,'lines_examined':total,'category_counts':dict(counts),'recent_allowlisted_events':events[-20:]}

def f3m106_recent_event_timing(root=ROOT):
    """Read-only chronological tail; never return payload, prices, labels, or identifiers."""
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():return []
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON')
        rows=db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE stream='F3M106_Yes_V4' AND json_extract(payload,'$.Kind')='Event' ORDER BY sequence DESC LIMIT 16")
        out=[]
        for seq,raw in rows:
            e=json.loads(raw)['Data'];b=e.get('State') or {}
            out.append({'sequence':seq,'kind':e.get('Kind'),'minute':e.get('Minute'),'observed':e.get('Observed'),'symbol':e.get('Symbol'),'state_observed':b.get('Observed')})
        return out[::-1]


def f3m107_funding_receipt_audit(root=ROOT):
    """Read broker cash flow receipts and recovery progression; no identifiers or mutations."""
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():return {}
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON')
        stream='F3M106_Yes_V4'
        header=db.execute("SELECT key,payload FROM f3m_replay_journal WHERE stream=? AND json_extract(payload,'$.Kind')='Header' ORDER BY sequence DESC LIMIT 1",(stream,)).fetchone()
        if not header:return {}
        key,raw=header;h=json.loads(raw)['Data'];baseline=h.get('Funding') or {}
        seen={};first_positive=None;event_counts={}
        for seq,raw in db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? AND sequence>2666 AND json_extract(payload,'$.Kind') IN ('Event','Result') ORDER BY sequence",(key,stream)):
            d=json.loads(raw)['Data'];kind=d.get('Kind','Result');event_counts[kind]=event_counts.get(kind,0)+1
            b=d.get('State') or {};balance=b.get('Balance')
            if balance is not None and balance>0 and first_positive is None:
                first_positive={'sequence':seq,'balance':balance,'equity':b.get('Equity'),'observed':b.get('Observed')}
            for f in b.get('CashFlows') or []:
                if 'Id' in f and f['Id'] not in seen:
                    seen[f['Id']]={'sequence':seq,'amount':f.get('Amount'),'observed':f.get('At'),'balance_after':f.get('BalanceAfter'),'equity_after':f.get('EquityAfter')}
        return {'baseline_balance':baseline.get('Balance'),'baseline_equity':baseline.get('Equity'),'head_at_startup_replacement':2666,'event_counts_after_head':event_counts,'first_positive_observation':first_positive,'distinct_external_cash_flow_receipts':list(seen.values()),'net_external_amount_after_head':sum(f['amount'] for f in seen.values() if isinstance(f['amount'],(float,int)))}

def legacy_and_data_service_inventory():
    """Inventory installed old units, only unit metadata and safe role classification."""
    import re
    units=subprocess.run(['systemctl','list-unit-files','--type=service,timer','--no-legend','--no-pager'],capture_output=True,text=True,timeout=10)
    found=[]
    for line in units.stdout.splitlines():
        fields=line.split()
        if not fields or not re.search(r'rizan|forex|ctrader|cbot|spotware|dukascopy|bridge|bootstrap125|f3m',fields[0],re.I):continue
        unit=fields[0]
        info=command('systemctl','show',unit,'--property=Id,ActiveState,SubState,UnitFileState,MainPID,MemoryCurrent,Description,TriggeredBy,Triggers','--no-pager')
        found.append(info)
    return found


def recent_quote_admission_audit(root=ROOT, window_minutes=20):
    """Bounded read-only count of journaled ticks and open frames in complete UTC minutes."""
    from collections import Counter
    from datetime import timedelta
    p=root/'f3m-portfolios.sqlite3'
    if not p.is_file():return {}
    end=datetime.now(timezone.utc).replace(second=0,microsecond=0)
    start=end-timedelta(minutes=window_minutes)
    symbols=('EURUSD','XAUUSD','BTCUSD')
    frame_names={'EURUSD':'Eur','XAUUSD':'Xau','BTCUSD':'Btc'}
    ticks={s:Counter() for s in symbols};opened={s:set() for s in symbols}
    counts=Counter();open_minutes=set();close_minutes=set();gap_minutes=set()
    latest_ticks={};seen=0;hit_boundary=False
    with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=3) as db:
        db.execute('PRAGMA query_only=ON')
        h=db.execute("SELECT key FROM f3m_replay_journal WHERE stream='F3M106_Yes_V4' LIMIT 1").fetchone()
        if not h:return {}
        for seq,raw in db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream='F3M106_Yes_V4' AND sequence>2666 ORDER BY sequence DESC LIMIT 100000",(h[0],)):
            seen+=1;j=json.loads(raw)
            if j.get('Kind')!='Event':continue
            e=j.get('Data',{});v=e.get('Minute')
            if not v:continue
            try:t=datetime.fromisoformat(v.replace('Z','+00:00'))
            except (ValueError,TypeError):continue
            if t<start:
                hit_boundary=True;break
            k=e.get('Kind');s=e.get('Symbol')
            if k=='Tick' and s in symbols and s not in latest_ticks:
                latest_ticks[s]=e.get('Observed')
            if t>=end:continue
            m=t.isoformat();counts[k]+=1
            if k=='Tick' and s in ticks:ticks[s][m]+=1
            elif k=='Open':
                open_minutes.add(m);frame=e.get('Frame') or {}
                for s in symbols:
                    if frame.get(frame_names[s]) is not None:opened[s].add(m)
            elif k=='Close':close_minutes.add(m)
            elif k=='Gap':gap_minutes.add(m)
    return {'start_utc':start.isoformat(),'end_utc':end.isoformat(),'complete_minutes_requested':window_minutes,'rows_examined':seen,'window_boundary_reached':hit_boundary,'journal_event_counts':dict(counts),'open_minutes':len(open_minutes),'close_minutes':len(close_minutes),'gap_minutes':len(gap_minutes),'assets':{s:{'journaled_tick_count':sum(ticks[s].values()),'minutes_with_ticks':len(ticks[s]),'open_frames_with_asset':len(opened[s]),'latest_journaled_tick_utc':latest_ticks.get(s),'min_ticks_per_nonempty_minute':min(ticks[s].values(),default=0),'max_ticks_per_minute':max(ticks[s].values(),default=0)} for s in symbols}}

if __name__=='__main__':
    for index in range(2):
        print('F3M_INSTANCE_OBSERVATION '+json.dumps(dict(snapshot(),capacity=capacity_snapshot(),trading_inventory=trading_inventory(),f3m105_financial_readiness=f3m105_financial_readiness(),f3m106_financial_readiness=f3m106_financial_readiness(),bridge_fault_summary=bridge_fault_summary(),f3m106_recent_event_timing=f3m106_recent_event_timing(),f3m107_funding_receipt_audit=f3m107_funding_receipt_audit(),legacy_and_data_service_inventory=legacy_and_data_service_inventory(),recent_quote_admission_audit=recent_quote_admission_audit()),separators=(',',':'),allow_nan=False),flush=True)
        if index<1:time.sleep(15)

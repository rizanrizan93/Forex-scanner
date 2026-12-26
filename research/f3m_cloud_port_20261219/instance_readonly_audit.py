"""Bounded, read-only F3M monitor. No broker lease, database writes or orders.

The former observer repeatedly scanned every historic stream and the entire
funding journal. That grows with uptime and can exhaust the runner timeout.
This monitor reads the target stream using key/stream/sequence, limits work,
and distinguishes a recent scan from cumulative transaction evidence.
"""
import json,sqlite3,subprocess,time,math
from pathlib import Path
from datetime import datetime,timezone,timedelta
from collections import Counter

ROOT=Path('/var/lib/rizan-f3m-bridge')
STREAM='F3M106_Yes_V4'
WINDOW_MINUTES=20
MAX_TAIL_ROWS=60000
SQL_BUDGET_SECONDS=25

def utc(t):return datetime.fromtimestamp(t,timezone.utc).isoformat()
def command(*args):
    try:
        r=subprocess.run(args,capture_output=True,text=True,timeout=5)
        return r.stdout.strip()[:400] if r.returncode==0 else 'unavailable'
    except (OSError,subprocess.TimeoutExpired):return 'unavailable'

def parse_time(value):
    if not isinstance(value,str):return None
    try:
        t=datetime.fromisoformat(value.replace('Z','+00:00'))
        return t.astimezone(timezone.utc) if t.tzinfo is not None else None
    except (ValueError,TypeError,OverflowError):return None

def safe_call(fn,fallback,errors,name):
    try:return fn()
    except Exception as e:
        errors.append({'stage':name,'type':type(e).__name__})
        return fallback

def latest_state(d):
    b=d.get('State')
    if not isinstance(b,dict):return None
    result={k:b.get(k) for k in ('Balance','Equity','Margin','Observed','Foreign','EquityPeak','MaximumDrawdown','StopOutLevel')}
    positions=b.get('Positions')
    result['position_count']=len(positions) if isinstance(positions,list) else None
    return result

def read_journal(root=ROOT,now=None,budget=SQL_BUDGET_SECONDS,max_rows=MAX_TAIL_ROWS):
    now=now or datetime.now(timezone.utc)
    p=root/'f3m-portfolios.sqlite3'
    out={'leases':[],'production_journals':[],'f3m106_financial_readiness':{},
         'f3m106_recent_event_timing':[],'recent_quote_admission_audit':{},
         'audit_scope':{'stream':STREAM,'mode':'bounded_read_only','max_rows':max_rows,'budget_seconds':budget}}
    if not p.is_file():
        out['audit_scope']['status']='db_not_found'
        return out
    deadline=time.monotonic()+budget
    end=now.replace(second=0,microsecond=0);start=end-timedelta(minutes=WINDOW_MINUTES)
    symbols=('EURUSD','XAUUSD','BTCUSD')
    frame_names={'EURUSD':'Eur','XAUUSD':'Xau','BTCUSD':'Btc'}
    ticks={s:Counter() for s in symbols};opened={s:set() for s in symbols}
    event_counts=Counter();open_minutes=set();close_minutes=set();gap_minutes=set()
    latest_ticks={};recent_events=[];claim_count=0;result_count=0;receipt_failures=0;failure_unknown=0
    receipt_errors=Counter();latest=None;latest_open=None;state=None;seen=0;tail_min=None
    head=None;first_header=None;old_boundary=False;group_claims=0;group_results=0;groups_checked=0;completed_unmatched_claims=0;completed_excess_results=0;latest_group_pending=0
    stop='not_started';selection=None;last_sequence=None;continuous=True;bad_timestamp_count=0
    # One short read transaction gives a coherent head and tail while the
    # live writer continues on WAL. No table/schema modifications.
    try:
        with sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=2) as db:
            db.execute('PRAGMA query_only=ON')
            db.set_progress_handler(lambda: int(time.monotonic()>=deadline),5000)
            db.execute('BEGIN')
            leases=list(db.execute("SELECT key,expires_at,touched_at FROM bridge_leases WHERE key LIKE ? LIMIT 12",('F3M:%:PORTFOLIO',)))
            out['leases']=[{'active_by_ttl':exp>now.timestamp(),'expires_in_seconds':round(exp-now.timestamp(),1),
                            'last_touch_age_seconds':round(now.timestamp()-touch,1)} for _,exp,touch in leases]
            def find_head(key):
                return db.execute("SELECT sequence FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence DESC LIMIT 1",(key,STREAM)).fetchone()
            candidates=[]
            for key,exp,touch in leases:
                row=find_head(key)
                if row:candidates.append((key,int(row[0]),exp>now.timestamp()))
            active=[r for r in candidates if r[2]]
            chosen=active if active else candidates
            if len(chosen)==1:
                key,head,_=chosen[0];selection='lease_key'
                out['selected_lease']=next({'active_by_ttl':exp>now.timestamp(),'expires_in_seconds':round(exp-now.timestamp(),1),'last_touch_age_seconds':round(now.timestamp()-touch,1)} for k,exp,touch in leases if k==key)
            elif len(chosen)>1:
                out['audit_scope']['status']='ambiguous_stream_key'
                return out
            else:
                # Cover old/expired leases without making a false claim about
                # identity. DISTINCT only reads indexed key/stream metadata.
                keys=list(db.execute("SELECT DISTINCT key FROM f3m_replay_journal WHERE stream=? LIMIT 2",(STREAM,)))
                if len(keys)!=1:
                    out['audit_scope']['status']='stream_missing_or_ambiguous'
                    return out
                key=keys[0][0];row=find_head(key)
                if not row:
                    out['audit_scope']['status']='stream_missing'
                    return out
                head=int(row[0]);selection='unique_stream_key'
            first=db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? ORDER BY sequence LIMIT 1",(key,STREAM)).fetchone()
            if first:
                # Only the initial header; not proof of the currently loaded .algo.
                obj=json.loads(first[1])
                if obj.get('Kind')=='Header':
                    h=obj.get('Data') or {}
                    first_header={k:h.get(k) for k in ('Version','Order','Symbols','Birth','WarmStart','Build')}
            # No global GROUP BY, no historical funding scan, no bootstrap decompression.
            # Recent counts are always explicitly scoped; no cumulative extrapolation.
            cursor=db.execute("SELECT sequence,payload FROM f3m_replay_journal WHERE key=? AND stream=? AND sequence<=? ORDER BY sequence DESC LIMIT ?",(key,STREAM,head,max_rows))
            stop='row_limit'
            for seq,raw in cursor:
                if time.monotonic()>=deadline:
                    stop='time_budget';break
                seq=int(seq)
                if last_sequence is not None and seq!=last_sequence-1:continuous=False
                last_sequence=seq;tail_min=seq;seen+=1
                j=json.loads(raw);kind=j.get('Kind');d=j.get('Data') or {}
                if kind=='Claim':claim_count+=1;group_claims+=1
                elif kind=='Result':
                    result_count+=1;group_results+=1
                    if d.get('Success') is False:
                        receipt_failures+=1
                        # Allowlisted categories only; no broker error text or request.
                        error=d.get('Error')
                        if error in ('ORDER_NOT_AUTHORIZED','BROKER_QUOTE_INVALID_OR_STALE','BROKER_VOLUME_OR_PROTECTION_INVALID','BROKER_MARGIN_OVER_50_PERCENT','POSITION_NOT_FOUND'):
                            receipt_errors[error]+=1
                        else:receipt_errors['other_or_broker_error']+=1
                    elif d.get('Success') is not True:failure_unknown+=1
                if state is None and kind in ('Event','Result'):
                    state=latest_state(d)
                if kind=='Event':
                    # Receipts follow their parent Event in the journal.
                    # The head group may still be in flight, so never label its
                    # unmatched claim a completed divergence.
                    if groups_checked==0:latest_group_pending=max(0,group_claims-group_results)
                    else:
                        completed_unmatched_claims+=max(0,group_claims-group_results)
                        completed_excess_results+=max(0,group_results-group_claims)
                    groups_checked+=1;group_claims=0;group_results=0
                    et=parse_time(d.get('Minute'));k=d.get('Kind');s=d.get('Symbol')
                    if latest is None:
                        latest={n:d.get(n) for n in ('Kind','Minute','Observed')}
                    if len(recent_events)<16:
                        b=d.get('State') or {}
                        recent_events.append({'sequence':seq,'kind':k,'minute':d.get('Minute'),'observed':d.get('Observed'),'symbol':s,'state_observed':b.get('Observed')})
                    if latest_open is None and k=='Open':
                        f=d.get('Frame') or {};m=d.get('Snapshot') or {}
                        latest_open={'minute':d.get('Minute'),'assets_present':[n for n in ('Eur','Xau','Btc') if f.get(n) is not None],
                                     'macro_snapshot_present':bool(m),'macro_produced':m.get('ProducedUtc'),'FF':m.get('ForexFactoryOk'),'BLS':m.get('BlsOk')}
                    if et is None:bad_timestamp_count+=1
                    else:
                        if k=='Tick' and s in symbols and s not in latest_ticks:latest_ticks[s]=d.get('Observed')
                        if et<start:
                            old_boundary=True
                        elif et<end:
                            minute=et.isoformat();event_counts[k]+=1
                            if k=='Tick' and s in ticks:ticks[s][minute]+=1
                            elif k=='Open':
                                open_minutes.add(minute);f=d.get('Frame') or {}
                                for a in symbols:
                                    if f.get(frame_names[a]) is not None:opened[a].add(minute)
                            elif k=='Close':close_minutes.add(minute)
                            elif k=='Gap':gap_minutes.add(minute)
                if old_boundary and latest is not None and state is not None:
                    stop='window_boundary';break
            else:
                if seen<max_rows:stop='stream_start'
    except (sqlite3.Error,OSError,ValueError,TypeError,KeyError) as e:
        stop='time_budget' if time.monotonic()>=deadline else 'read_error'
        out['audit_scope']['error_type']=type(e).__name__
    # A partial result must remain visibly partial, not a fake zero.
    if head is None:
        out['audit_scope'].update(status=stop,selection=selection)
        return out
    # Cumulative counts require the complete contiguous stream, not a tail.
    exact=bool(tail_min==1 and seen==head and continuous and stop!='read_error' and stop!='time_budget')
    scope={'from_sequence':tail_min,'through_sequence':head,'rows_scanned':seen,'continuous':continuous,
           'scope':'bounded_tail','recent_claims':claim_count,'recent_results':result_count,
           'recent_failed_results':receipt_failures,'recent_result_status_unknown':failure_unknown,
           'recent_failure_categories':dict(receipt_errors),'cumulative_verified':exact,'stop':stop,
           'completed_event_groups_checked':max(0,groups_checked-1),'completed_groups_unmatched_claims':completed_unmatched_claims,
           'completed_groups_excess_results':completed_excess_results,'head_group_pending_claims':latest_group_pending}
    out['production_journals']=[{'stream':STREAM,'head':head,'latest_event':latest,'latest_open':latest_open,
           'header':first_header,'header_scope':'initial_header_only',
           'broker_claims_recorded':claim_count if exact else None,
           'broker_results_recorded':result_count if exact else None,'claim_result_scope':scope}]
    out['f3m106_financial_readiness']={'order':(first_header or {}).get('Order'),
           'latest_observed_broker_state':state}
    out['f3m106_recent_event_timing']=recent_events[::-1]
    out['recent_quote_admission_audit']={
         'start_utc':start.isoformat(),'end_utc':end.isoformat(),'complete_minutes_requested':WINDOW_MINUTES,
         'rows_examined':seen,'window_boundary_reached':old_boundary,
         'coverage_verified':bool(old_boundary and continuous and not bad_timestamp_count and stop=='window_boundary'),
         'journal_event_counts':dict(event_counts),'open_minutes':len(open_minutes),'close_minutes':len(close_minutes),'gap_minutes':len(gap_minutes),
         'assets':{s:{'journaled_tick_count':sum(ticks[s].values()),'minutes_with_ticks':len(ticks[s]),
            'open_frames_with_asset':len(opened[s]),'latest_journaled_tick_utc':latest_ticks.get(s),
            'min_ticks_per_nonempty_minute':min(ticks[s].values(),default=0),'max_ticks_per_minute':max(ticks[s].values(),default=0)} for s in symbols}}
    out['audit_scope'].update(status='observed' if stop=='window_boundary' else 'partial',selection=selection,
                             rows=seen,end_reason=stop,bad_timestamps=bad_timestamp_count,elapsed_seconds=round(budget-(deadline-time.monotonic()),3))
    return out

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



def host_restart_history():
    """Bounded, read-only historical host/bridge termination metadata."""
    import re
    from collections import Counter
    state=command('systemctl','show','rizan-f3m-bridge.service','--property=NRestarts,ExecMainStartTimestamp,ActiveEnterTimestamp,Result,ExecMainCode,ExecMainStatus','--no-pager')
    def scan(args,patterns):
        run=subprocess.run(args,capture_output=True,text=True,timeout=10)
        counts=Counter();events=[]
        for line in run.stdout.splitlines():
            try:row=json.loads(line)
            except (ValueError,TypeError):continue
            msg=str(row.get('MESSAGE',''))
            cats=[k for k,p in patterns.items() if re.search(p,msg,re.I)]
            if cats:
                for k in cats:counts[k]+=1
                try:when=utc(int(row['__REALTIME_TIMESTAMP'])/1e6)
                except (KeyError,ValueError,TypeError):when=None
                events.append({'utc':when,'categories':cats})
        return {'command_exit':run.returncode,'category_counts':dict(counts),'recent_allowlisted_events':events[-20:]}
    bridge=scan(['journalctl','-u','rizan-f3m-bridge.service','--since','7 days ago','-n','1000','-o','json','--no-pager'],
        {'service_started':r'Started .*bridge','service_stopped':r'Stopped .*bridge','process_exit':r'Main process exited|Failed with result','oom':r'out of memory|oom-kill|Killed process','lease_expired':r'LEASE_EXPIRED|lease expired','lease_busy':r'LEASE_BUSY|lease busy','connection_timeout':r'timed out|TimeoutError'})
    kernel=scan(['journalctl','-k','--since','7 days ago','--grep','out of memory|oom-kill|Killed process|oom_reaper','-n','100','-o','json','--no-pager'],
        {'oom_related':r'out of memory|oom-kill|Killed process|oom_reaper','bridge_named':r'rizan-f3m-bridge'})
    return {'host_uptime_seconds':float(Path('/proc/uptime').read_text().split()[0]),'service_status':state,'bridge_7d_bounded_last_1000_lines':bridge,'kernel_oom_current_boot_7d_bounded_last_100_matches':kernel}
    
def observe(root=ROOT):
    errors=[];started=time.monotonic()
    now=datetime.now(timezone.utc)
    out={'utc':now.isoformat(),'observer':'read_only_no_account_lease','audit_revision':'bounded-v2',
         'service':command('systemctl','show','rizan-f3m-bridge.service','--property=ActiveState,SubState,MemoryCurrent','--no-pager')}
    out.update(safe_call(lambda:read_journal(root,now),{'audit_scope':{'status':'unavailable','stream':STREAM}},errors,'journal'))
    out['capacity']=safe_call(lambda:capacity_snapshot(root),{},errors,'capacity')
    out['bridge_fault_summary']=safe_call(bridge_fault_summary,{},errors,'bridge_fault_summary')
    out['host_restart_history']=safe_call(host_restart_history,{},errors,'host_restart_history')
    out['observation_errors']=errors
    out['elapsed_seconds']=round(time.monotonic()-started,3)
    return out

def finite_json(value):
    if isinstance(value,float) and not math.isfinite(value):return None
    if isinstance(value,dict):return {k:finite_json(v) for k,v in value.items()}
    if isinstance(value,list):return [finite_json(v) for v in value]
    return value

if __name__=='__main__':
    # Emit one bounded observation even when some host checks fail.
    # This process never acquires a lease or calls an order endpoint.
    print('F3M_INSTANCE_OBSERVATION '+json.dumps(finite_json(observe()),separators=(',',':'),allow_nan=False),flush=True)

"""Causal historical metadata for native financial warm recovery. No order API."""
from bisect import bisect_right
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime,timedelta,timezone
from pathlib import Path
from zoneinfo import ZoneInfo
import base64,gzip,json,math,os,re,threading,shutil
import pandas as pd
from pandas.tseries.holiday import USFederalHolidayCalendar
from pandas.tseries.offsets import CustomBusinessDay
from cbot_bridge import feeds,treasury
UTC=timezone.utc

def minute(t):return int(t.timestamp()//60)
def ff_week(body):
    text=body.decode('utf8')
    match=re.search(r'window\.calendarComponentStates\[\d+\]\s*=\s*\{\s*days:\s*',text)
    if not match:raise ValueError('FF_HISTORY_SCHEMA')
    days,_=json.JSONDecoder().raw_decode(text[match.end():])
    if not isinstance(days,list) or len(days)!=7:raise ValueError('FF_HISTORY_WEEK_INCOMPLETE')
    starts=[int(d['dateline']) for d in days]
    if any(not 23*3600<=b-a<=25*3600 for a,b in zip(starts,starts[1:])):raise ValueError('FF_HISTORY_DAY_GAP')
    events=[]
    for day in days:
        for event in day.get('events',[]):
            if str(event.get('currency','')).upper()!='USD' or not feeds.category(event.get('name','')):continue
            if event.get('timeMasked') or not isinstance(event.get('dateline'),(int,float)):raise ValueError('FF_HISTORY_UNTIMED_RELEVANT_EVENT')
            events.append(int(event['dateline'])/60)
    return starts[0]//60,(starts[-1]+86400)//60,events

def yield_rows(body,series):
    d=pd.read_csv(__import__('io').BytesIO(body));d=d.dropna(subset=[series]);d=d[pd.to_numeric(d[series],errors='coerce').notna()]
    values=pd.to_numeric(d[series]).to_numpy();dates=pd.to_datetime(d.DATE).dt.normalize();biz=CustomBusinessDay(calendar=USFederalHolidayCalendar())
    available=pd.DatetimeIndex([v+2*biz for v in dates]).tz_localize('America/New_York').tz_convert('UTC')
    return [(int(at.value//60_000_000_000),float(values[i]-values[i-1])) for i,at in enumerate(available) if i]

def crop(changes,start,end):
    times=[x[0] for x in changes];i=bisect_right(times,start)-1
    result=[[start,changes[i][1]]] if i>=0 else []
    result.extend(x for x in changes[max(i+1,0):] if start<x[0]<end)
    return result

class HistoricalAdmission:
    def __init__(self,archive,state):
        self.archive=json.loads(gzip.decompress(Path(archive).read_bytes()));self.state=Path(state);self.lock=threading.RLock()
        seed=Path(archive).with_name('initial_admission_tail.json.gz')
        if not self.state.exists() and seed.exists():
            self.state.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(seed,self.state);self.state.chmod(0o600)
        self.tail={'from':self.archive['through'],'through':self.archive['through'],'changes':[],'near_news':[]}
        if self.state.exists():
            saved=json.loads(gzip.decompress(self.state.read_bytes()))
            if saved.get('from')!=self.archive['through']:raise ValueError('ADMISSION_TAIL_IDENTITY')
            self.tail=saved
    def persist(self):
        self.state.parent.mkdir(parents=True,exist_ok=True)
        tmp=self.state.with_suffix('.tmp');raw=gzip.compress(json.dumps(self.tail,separators=(',',':')).encode(),mtime=0)
        with tmp.open('wb') as f:f.write(raw);f.flush();os.fsync(f.fileno())
        os.chmod(tmp,0o600);os.replace(tmp,self.state)
        fd=os.open(self.state.parent,os.O_RDONLY)
        try:os.fsync(fd)
        finally:os.close(fd)
    def refresh(self,now=None):
        now=now or datetime.now(UTC);end=minute(now);start=self.tail['through']
        if end<=start:return
        def yields(s):return yield_rows(treasury.series_csv(s,now,feeds.fetch),s)
        with ThreadPoolExecutor(max_workers=2) as pool:
            nominal,real=list(pool.map(yields,['DGS10','DFII10']))
        # An event up to 495 minutes in the future blocks historical admission.
        begin=datetime.fromtimestamp(start*60,UTC).astimezone(ZoneInfo('America/New_York'))
        week=(begin-timedelta(days=(begin.weekday()+1)%7)).date();last=datetime.fromtimestamp((end+495)*60,UTC).date()
        weeks=[]
        while week<=last:
            weeks.append(week);week+=timedelta(days=7)
        def calendar(day):
            url='https://www.forexfactory.com/calendar?week='+day.strftime('%b%d.%Y').lower()+'&perpage=1000'
            cache=self.state.parent/('ff-week-'+str(day)+'.json')
            if cache.exists() and day<now.date()-timedelta(days=14):return tuple(json.loads(cache.read_text()))
            last=None
            for attempt in range(3):
                try:
                    result=ff_week(feeds.fetch(url,now,timedelta(minutes=15)))
                    cache.parent.mkdir(parents=True,exist_ok=True);cache.write_text(json.dumps(result));return result
                except Exception as error:last=error
            local=now.astimezone(ZoneInfo('America/New_York'))
            current=(local-timedelta(days=(local.weekday()+1)%7)).date()
            if day==current:
                events,first,stop=feeds.ff_events(feeds.fetch(feeds.FF,now,timedelta(minutes=15)),now)
                return minute(first),minute(stop),[datetime.fromisoformat(e['AtUtc'].replace('Z','+00:00')).timestamp()/60 for e in events]
            raise last
        with ThreadPoolExecutor(max_workers=4) as pool:calendars=list(pool.map(calendar,weeks))
        intervals=sorted((a,b) for a,b,_ in calendars);cursor=start-30
        for a,b in intervals:
            if b<=cursor:continue
            if a>cursor:raise ValueError('FF_HISTORY_COVERAGE_GAP')
            cursor=b
        if cursor<end+495:raise ValueError('FF_HISTORY_FUTURE_COVERAGE_GAP')
        events=sorted(set(e for _,_,es in calendars for e in es))
        blocked=[(math.ceil(t-495),math.floor(t+30)+1) for t in events]
        near=[(math.ceil(t-5),math.ceil(t+30)) for t in events]
        # Evaluate only the requested new minutes; this freezes the certified past
        # once. Later revisions cannot rewrite donor performance already consumed.
        changes=[];nidx=ridx=0;prev=None
        for t in range(start,end):
            while nidx+1<len(nominal) and nominal[nidx+1][0]<=t:nidx+=1
            while ridx+1<len(real) and real[ridx+1][0]<=t:ridx+=1
            news=any(a<=t<b for a,b in blocked)
            n=nominal[nidx];r=real[ridx]
            if n[0]>t or r[0]>t or t-n[0]>10080 or t-r[0]>10080:mask=0
            else:mask=(int(r[1]<=0)+2*int(n[1]>=0)) if not news else 0
            if mask!=prev:changes.append([t,mask]);prev=mask
        with self.lock:
            if self.tail['through']!=start:raise ValueError('ADMISSION_TAIL_CONCURRENT_CHANGE')
            old=self.tail['changes']
            if old and changes and old[-1][1]==changes[0][1]:changes=changes[1:]
            self.tail['changes']=old+changes
            self.tail['near_news']=sorted(set(tuple(x) for x in self.tail['near_news']+[[max(a,start),min(b,end)] for a,b in near if a<end and b>start]))
            self.tail['through']=end;self.persist()
    def query(self,start,end):
        if type(start) is not int or type(end) is not int or not self.archive['from']<=start<end or end-start>12*366*1440:raise ValueError('ADMISSION_HISTORY_RANGE')
        with self.lock:
            if end>self.tail['through']:return {'ready':False,'through':self.tail['through']}
            changes=self.archive['changes']+self.tail['changes']
            # Prefix roll/spread are exact archived metadata, never reconstructed.
            result={'schema':1,'from':start,'through':end,'archive_through':self.archive['through'],
                    'changes':crop(changes,start,end),'spread_changes':crop(self.archive['spread_changes'],start,min(end,self.archive['through'])),
                    'roll_changes':crop(self.archive['roll_changes'],start,min(end,self.archive['through'])),
                    'last_archive_roll':self.archive['roll_changes'][-1][1],
                    'near_news':[[a,b] for a,b in self.tail['near_news'] if a<end and b>start],
                    'source_sha256':self.archive['source_sha256'],'historical_macro_vintages_certified':False}
            raw=json.dumps(result,separators=(',',':')).encode()
            return {'ready':True,'encoding':'gzip-base64','bytes':len(raw),'payload':base64.b64encode(gzip.compress(raw,mtime=0)).decode()}

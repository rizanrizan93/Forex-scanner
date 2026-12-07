"""Streaming handoff gate matching CP95's preregistered eligibility rule.
A receipt adapter tests an online event consumer; it does not run a new shadow trader.
"""
from collections import deque
from datetime import datetime,timedelta,timezone
from pathlib import Path
import bisect,hashlib,heapq,json,mmap,sys,math
UTC=timezone.utc
START=datetime(2012,1,1,tzinfo=UTC); END=datetime(2026,11,14,tzinfo=UTC)
def dt(x): return datetime.fromisoformat(x.replace('Z','+00:00'))
class ShadowGate:
 def __init__(self):
  self.marks=deque();self.exits=deque();self.graduation=None;self.last=None
 def push(self,at,kind,value=None):
  if self.last is not None and at<self.last:raise ValueError('out-of-order shadow event')
  self.last=at
  if kind=='graduation':
   if self.graduation is not None:raise ValueError('duplicate graduation')
   self.graduation=at
  elif kind=='mark':
   if not math.isfinite(value) or value<=0:raise ValueError('invalid equity')
   self.marks.append((at,value))
  elif kind=='settlement':self.exits.append(at)
  else:raise ValueError('unknown event')
 def eligible(self,day):
  if self.last is not None and self.last>=day:raise ValueError('same-day/future event supplied')
  long=day-timedelta(days=365);short=day-timedelta(days=90)
  while len(self.marks)>1 and self.marks[1][0]<=long:self.marks.popleft()
  while self.exits and self.exits[0]<long:self.exits.popleft()
  if self.graduation is None or long<self.graduation or len(self.exits)<15 or not self.marks or self.marks[0][0]>long:return False
  marks=list(self.marks);t=[x[0] for x in marks];mid=bisect.bisect_right(t,short)-1
  if mid<0:return False
  a,b,c=marks[0][1],marks[mid][1],marks[-1][1];peak=a;dd=0.
  for _,e in marks:peak=max(peak,e);dd=max(dd,1-e/peak)
  return c>a and c>b and dd<.60

def consume(events,stop=END):
 # Only one upcoming timestamp is buffered. Its data never enters the gate before maturity.
 events=iter(events);event=next(events,None);g=ShadowGate();days=[];day=START
 while day<stop:
  while event is not None and event[0]<day:
   g.push(*event);event=next(events,None)
  if g.eligible(day):days.append(int(day.strftime('%Y%m%d')))
  day+=timedelta(days=1)
 return days

def receipt_events(path):
 # Memory bounded: extract only the compact arrays, never the full order ledger.
 with open(path,'rb') as f,mmap.mmap(f.fileno(),0,access=mmap.ACCESS_READ) as m:
  def extract(k,opening,closing):
   start=m.find(('"'+k+'":').encode())+len(k)+3
   assert m[start:start+1]==opening
   # EquityCurve and Ledger rows are flat JSON objects; use the first array terminator.
   if opening==b'[':end=m.find(b']',start)+1
   else:
    end=m.find(closing,start)+1
   return json.loads(m[start:end])
  marks=extract('EquityCurve',b'[',b']');trades=extract('Ledger',b'[',b']')
  # The nested SeedAudit is not parsed; find its unique graduation field.
  i=m.find(b'"GraduatedUtc":"')+len(b'"GraduatedUtc":"');g=dt(m[i:m.find(b'"',i)].decode())
 return list(heapq.merge([(dt(r['At']),'mark',float(r['Equity'])) for r in marks],sorted((dt(r['Exit']),'settlement',None) for r in trades if r['Origin']!='SEED'),[(g,'graduation',None)],key=lambda e:e[0]))

def main():
 p=Path(__file__).resolve().parent;events=receipt_events(sys.argv[1]);expected=[int(x) for x in (p/'cp95_shadow_gate/gate_D1_756.txt').read_text().splitlines()];actual=consume(events);assert actual==expected,(len(actual),len(expected))
 tests=[]
 for year in (2016,2018,2021,2024,2026):
  cut=datetime(year,1,1,tzinfo=UTC);ref=[d for d in expected if d<year*10000+101];prefix=[e for e in events if e[0]<cut]
  assert consume(prefix,cut)==ref
  shock=[(t,k,v*20 if k=='mark' and t>=cut else v) for t,k,v in events];assert consume(shock,cut)==ref
  tests.append({'cut':cut.isoformat(),'days':len(ref),'physical_event_prefix_equal':True,'future_mark_shock_equal':True})
 # Contract checks reject future/same-day marks, nonpositive equity, and nonmonotone input.
 g=ShadowGate();g.push(START,'mark',100);rejected=0
 for fn in (lambda:g.eligible(START),lambda:g.push(START-timedelta(days=1),'mark',100),lambda:g.push(START,'mark',0)):
  try:fn()
  except ValueError:rejected+=1
 assert rejected==3
 result={'classification':'ONLINE_EVENT_CONSUMER_PARITY_NOT_CONCURRENT_NATIVE_SHADOW','source':'CP93 native receipt (historically selected donor)','events':len(events),'gate_days':len(actual),'first_day':actual[0],'exact_cp95_parity':True,'prefix_future_tests':tests,'invalid_event_rejections':rejected,'limitations':'No native shadow trader newly executed by this script. Historical SOURCE15 universe unchanged. Event prefix tests do not prove full native market prefix.'}
 (p/'CP97_ONLINE_SHADOW_GATE_TEST.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()

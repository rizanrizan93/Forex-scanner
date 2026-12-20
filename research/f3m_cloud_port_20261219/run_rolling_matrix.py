"""Run private offline native pilot windows. No data uploads and no broker I/O."""
import argparse,concurrent.futures,datetime as dt,json,os,subprocess,time
from pathlib import Path
p=argparse.ArgumentParser();p.add_argument('--runner',type=Path,required=True);p.add_argument('--dotnet',type=Path,required=True);p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--years',nargs='+',type=int,required=True);p.add_argument('--workers',type=int,default=3);a=p.parse_args()
a.output.mkdir(exist_ok=True,parents=True);a.output=a.output.resolve()
cutoff=dt.datetime(2026,10,9,20,59,tzinfo=dt.timezone.utc)
def run(year):
 start=dt.datetime(year,1,1,tzinfo=dt.timezone.utc);end=min(cutoff,dt.datetime(year+5,1,1,tzinfo=dt.timezone.utc));dest=a.output/str(year);dest.mkdir(exist_ok=True);log=a.output/f'{year}.log'
 if len(list(dest.glob('F3M106-*.json')))==4:return {'year':year,'status':'already_complete'}
 cmd=[str(a.dotnet.resolve()),str(a.runner.resolve()),'--funding-pilot',str((a.data/'eur.csv').resolve()),str((a.data/'xau.csv').resolve()),str((a.data/'btc.csv').resolve()),start.isoformat(),end.isoformat(),str(dest)]
 env=os.environ.copy();env['DOTNET_ROOT']=str(a.dotnet.resolve().parent)
 clock=time.monotonic();print(f'START {year} {end.isoformat()}',flush=True)
 with log.open('w') as f:
  r=subprocess.run(cmd,stdout=f,stderr=subprocess.STDOUT,env=env)
 outputs=list(dest.glob('F3M106-*.json'))
 result={'year':year,'until':end.isoformat(),'exit':r.returncode,'results':len(outputs),'seconds':round(time.monotonic()-clock,2),'status':'complete' if r.returncode==0 and len(outputs)==4 else 'failed'}
 print('YEAR_RESULT',json.dumps(result),flush=True);return result
with concurrent.futures.ThreadPoolExecutor(max_workers=a.workers) as pool:
 fs=[pool.submit(run,y) for y in a.years];results=[]
 for f in concurrent.futures.as_completed(fs):
  results.append(f.result());(a.output/'progress.json').write_text(json.dumps(sorted(results,key=lambda x:x['year']),indent=2)+'\n')

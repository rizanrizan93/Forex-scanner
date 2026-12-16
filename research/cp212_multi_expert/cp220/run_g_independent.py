#!/usr/bin/env python3
"""Native independent G shadow reference. Never adds actual portfolio cash."""
import argparse,gzip,hashlib,json,os,subprocess
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

def sha(p):
    with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def load(p):return json.loads(p.read_text())
def dump(p,r):
    tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(r,indent=2)+'\n');tmp.replace(p)
def main(root,year,capital,jobs):
    root=root.resolve();assert year in (2024,2025) and capital>0
    runtime=root/'f4g/runtime';dll=sha(runtime/'NovemberReplay.dll');assert dll=='9d87008c55015724bbb5ea8f1375f7a151e5cd188a558841ed3ef9260f42cf34'
    subprocess.run(['sha256sum','--quiet','-c','SHA256SUMS'],cwd=runtime,check=True)
    pp=root/('native/plan.json' if year==2024 else 'priority/2025/native/plan.json');plan=load(pp);inputs=root/('pilot' if year==2024 else 'prepared/2025');spec=next(c for c in plan['cohorts'] if c['id']==f'Y{year}_C100')
    for k,v in plan['locked_files'].items():assert sha(inputs/k)==v,(k,'input mismatch')
    mp=inputs/spec['profiles']['M']['file'];m=load(mp)[0];assert m['EarlyMask']==5 and m['EarlyThreshold']==1000 and m['Seed'] is None
    cid=f'G{year}_C{capital}';dest=root/f'independent_{cid}';dest.mkdir(exist_ok=True);profile=dest/'profile.json';g=dict(m,Id=f'CP220F4M_{cid}',EarlyMask=7,EarlyThreshold=1e100)
    if profile.exists():assert load(profile)==[g]
    else:dump(profile,[g])
    contract={'schema':'CP220F4M_NATIVE_G_REFERENCE_V1','cohort':cid,'capital':capital,'birth_utc':spec['birth_utc'],'cutoff_utc':spec['cutoff_utc'],'source_plan_sha256':sha(pp),'source_M_profile_sha256':sha(mp),'G_profile_sha256':sha(profile),'runtime_sha256':dll,'costs':[1,2],'locked_files':plan['locked_files']}
    cp=dest/'reference_contract.json'
    if cp.exists():assert load(cp)==contract
    else:dump(cp,contract)
    def run(cost):
        out=dest/str(cost);out.mkdir(exist_ok=True);receipt=out/f'{g["Id"]}_B_cost{cost}.json.gz';a=out/'accepted.json'
        if a.exists():
            row=load(a);assert row['contract_sha256']==sha(cp) and row['receipt_sha256']==sha(receipt);return row
        assert not receipt.exists(),'unaccepted receipt: inspect before retry'
        env={k:os.environ[k] for k in ('PATH','HOME','TMPDIR','LANG','LC_ALL','DOTNET_ROOT') if k in os.environ};env.update(DOTNET_GCHeapHardLimit='0x65000000',DOTNET_gcServer='0',DOTNET_PROCESSOR_COUNT='1');env.update({k:str(inputs/v[4:]) if v.startswith('dir:') else str(inputs/v[5:]) if v.startswith('file:') else v for k,v in spec['common_env'].items()});env.update(BTC_INPUT=str(inputs/spec['inputs']['btc']),MACRO_DATA=str(inputs/spec['inputs']['macro']),SEED_DATA=str(inputs/spec['inputs']['seed_dir']),RESEARCH_CONFIGS=str(profile),RESEARCH_COST=str(cost),RESEARCH_PATH='B',CP220F4_REFERENCE_ONLY='1',CP220F4_SHADOW_CAPITAL=str(capital))
        with (out/'native.log').open('w') as f:subprocess.run([str(runtime/'NovemberReplay'),str(inputs/spec['inputs']['xau']),str(inputs/spec['inputs']['eur']),str(out/'out.json'),'annual',str(year),str(spec['end_year'])],env=env,stdout=f,stderr=subprocess.STDOUT,check=True)
        with gzip.open(receipt,'rt') as f:r=json.load(f)
        s=r['Summary'];assert s['cfg']['Name']==g['Id']+'_B' and s['cfg']['Cost']==cost and s['cfg']['Leverage']==200 and not s['cfg']['Adverse'];assert s['TotalContributions']==capital and not r['CashFlows'] and s['ActualCutoff']==spec['cutoff_utc'];assert not r.get('CP220F',{}).get('Enabled',False) and not r.get('PortfolioSelectorAudit',{}).get('Enabled',False);assert s['OpenPositions']==s['ErrorCount']==s['TerminalForcedCloses']==0 and not s['AccountingBlock'] and not s['Quarantined'] and not r['Errors'] and not r['Open']
        balance=s['EndingBalance'];res=abs(capital+sum(t['Pnl'] for t in r['Ledger'])-balance);ores=abs(capital+sum(t['NetProfit'] for t in r['OrderLedger'])-balance);assert max(res,ores)<=max(1e-6,abs(balance)*1e-10)
        row={'cohort':cid,'start':year,'capital':capital,'cost':cost,'balance':balance,'dd':s['MaxEquityDDPct'],'margin':s['MaxObservedMarginPct'],'baskets':s['Baskets'],'PF':s['PF'],'receipt_sha256':sha(receipt),'contract_sha256':sha(cp),'profile_sha256':sha(profile),'runtime_sha256':dll,'ledger_residual':res,'order_residual':ores};dump(a,row);print(json.dumps(row),flush=True);return row
    with ThreadPoolExecutor(max_workers=jobs) as pool:list(pool.map(run,[1,2]))
if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--root',type=Path,default=Path.cwd());p.add_argument('--year',type=int,required=True);p.add_argument('--capital',type=int,required=True);p.add_argument('--jobs',type=int,choices=[1,2],default=2);a=p.parse_args();main(a.root,a.year,a.capital,a.jobs)

#!/usr/bin/env python3
"""Audit pinned fresh CP17 control, then compare exact same-cost V4.
Only complete native receipt and gate sidecar; no estimated results.
"""
import argparse,json,math,hashlib
from pathlib import Path
from cp33_pair_audit import read,extract,compare,require
from cp33_common_mc import audit as mc_audit
from cp33_matched_basket_audit import load as match_load,compare as match_compare
P=Path(__file__).resolve().parent
REF={1:{'hash':'e0965272e6274c5cdd8063a323cda5f26ca2de0349116ae0bc66b8adee596aca','balance':804627299.3579174,'dd':31.63927491814695,'baskets':2844,'fills':145996,'requests':146135,'mc':[50.86722932423693,46.97097405627581,44.47340257194935,42.16942420985424],'handoff':1077103.8989998214},2:{'hash':'33cb20933c55a22e6a5bd94a6ee455369e56081f8bbba5c2d6719b26b12f8bff','balance':292860841.6488881,'dd':35.57996389017945,'baskets':2814,'fills':68215,'requests':68369,'mc':[55.72240045927755,54.45727458944587,51.147826115953976,48.482293799198814],'handoff':534732.291000322}}

def run(cost):
    out=P/'runs'/f'CP33_CONTROL_CP17_B{cost}';p=out/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz'
    ref=REF[cost];require((out/'exit_code').read_text().strip()=='0','nonzero native exit')
    r,h=read(p);require(h==ref['hash'],'CP17 raw parity failed');a=extract(r)
    s=r['SeedAudit'];diagnostics=r['Diagnostics'];del r
    require(a['cost']==cost,'wrong cost')
    for k in ('balance','dd','baskets','fills','requests'):require(math.isclose(a[k],ref[k],rel_tol=1e-12,abs_tol=1e-8),'archive mismatch '+k)
    require(s['GraduatedUtc']=='2019-06-20T07:15:00Z' and math.isclose(s['GraduationBalance'],ref['handoff'],abs_tol=.01,rel_tol=1e-12),'handoff parity failed')
    gate_path=out/'receipt.json.v5_gate.json';gate=json.loads(gate_path.read_text());require(gate['Unresolved']==0,'unresolved reservation');require(gate['accepted']==a['fills'],'gate fills mismatch')
    require(gate['seedSizing'] and gate['seedCap']==.06 and gate['growthEnabled'],'wrong CP17 switches')
    cfg=gate['growthConfig'];require(cfg['SymbolStressCap']==.04 and cfg['PortfolioStressCap']==.10 and cfg['MarginCap']==.5 and cfg['Stress']==1.5 and cfg['UncappedPositions'] and cfg['BrokerMaxPositions'] is None,'wrong hard caps')
    require(gate['preflightBlocked']+gate['preflightReduced']<=gate['preflightCalls'],'preflight counters inconsistent')
    m=mc_audit(p);require(all(abs(m['blocks'][str(b)]['P95DDPct']-v)<1e-9 for b,v in zip((12,24,48,96),ref['mc'])),'MC parity failed')
    q=P/'runs'/f'CP33_CONTROL_V4_B{cost}'/f'INCUMBENT_SHADOW_OVERLAY_FULL_B_cost{cost}.json.gz';r,vh=read(q);v=extract(r);del r
    _,vl,_=match_load(q);_,cl,_=match_load(p);pairs=match_compare(vl,cl)
    result={'classification':'fresh CP17 native terminal + sampled-equity block bootstrap; paired V4 accounting, NOT isolated causal effect','raw_sha256':h,'v4_sha256':vh,'cost':cost,'exact_archived_receipt_parity':True,'exact_archive_mc_parity':True,'cp17':a,'handoff':{k:s[k] for k in ('GraduatedUtc','GraduationBalance','SeedMaxEquityDDPct','Entries','Requests')},'diagnostics':diagnostics,'gate':gate,'gate_counters':{'attempts_minus_accepted_and_denied':gate['attempts']-gate['accepted']-sum(gate['denied'].values()),'preflight_reduced_fraction':gate['preflightReduced']/max(1,gate['preflightCalls']),'preflight_blocked_fraction':gate['preflightBlocked']/max(1,gate['preflightCalls'])},'mc':m,'v4_comparison':compare(v,a),'matched_baskets':pairs,'promotion':False,'limitations':['Legacy seed retrospective, not prospective causal selection.','Synthetic M1 execution, no broker-certified exposure and stopout.','Growth-only frequency gate evaluated separately from full period.','Matching does not establish causal factor contribution.']}
    with (out/'cp17_control_audit.json').open('x') as f:json.dump(result,f,indent=2,allow_nan=False);f.write('\n')
    print(json.dumps({'cost':cost,'balance':a['balance'],'dd':a['dd'],'growth_frequency':a['growth_baskets_month_2020_2026'],'mc_worst_p95':m['worst_p95'],'gate':gate,'gate_counters':result['gate_counters'],'matched_groups':pairs},indent=2),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cost',type=int,choices=(1,2));a=p.parse_args();run(a.cost)

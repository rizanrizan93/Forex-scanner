#!/usr/bin/env python3
"""Derive exact dynamic-symbol runner/auditor from pinned portfolio versions."""
from pathlib import Path
import hashlib
P=Path(__file__).resolve().parent
S=P/'run_cp33_portfolio_train.sh';s=S.read_text();assert hashlib.sha256(s.encode()).hexdigest()=='8db08bd4486f7ba64350ef48576c00a6cdf4da72682ffc501b9b8c735ae822a1'
s=s.replace('Independent portfolio envelope.','Independent dynamic symbol envelope.').replace('CONTROL/PORTFOLIO06/PORTFOLIO08/PORTFOLIO09','CONTROL/STATIC08/DYN_EARLY/DYN_LATE').replace('CONTROL|PORTFOLIO06|PORTFOLIO08|PORTFOLIO09','CONTROL|STATIC08|DYN_EARLY|DYN_LATE').replace('portfolio_runs','dynamic_runs').replace('runtime_portfolio','runtime_dynamic_symbol').replace('RESEARCH_CP33_PORTFOLIO_FACTOR','RESEARCH_CP33_DYNAMIC_SYMBOL').replace('cp33_portfolio_train_audit.py','cp33_dynamic_train_audit.py')
start=s.index('if [[ "$arm" != CONTROL ]]; then');end=s.index('for v in ${!RESEARCH_@}',start)
s=s[:start]+'''if [[ "$arm" == DYN_* ]]; then
 for ref in CONTROL STATIC08; do
  for n in 1 2; do
   d="$train/dynamic_runs/${ref}_B$n";[[ $(cat "$d/exit_code") == 0 ]];test -s "$d/audit.json"
   case "$ref$n" in CONTROL1) h=9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9;; CONTROL2) h=41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1;; STATIC081) h=980ad0e4f3379a43a90bf8d49d7f623af5233011fd20d9c5418464718f4b4eaa;; STATIC082) h=6951f03f687a35a497493574c01cf556b4502126a7a5012be2f24a435099e9c7;; esac
   printf '%s  %s\\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
  done
 done
fi
'''+s[end:]
(P/'run_cp33_dynamic_train.sh').write_text(s)
S=P/'cp33_portfolio_train_audit.py';s=S.read_text();assert hashlib.sha256(s.encode()).hexdigest()=='4733336eb8232752e0b79d4c1681a654977c5b23929e72efc5b78826ea101092'
s=s.replace('CP33 portfolio envelope','CP33 dynamic symbol envelope').replace('portfolio_runs','dynamic_runs').replace('cp33PortfolioFactor','cp33DynamicFactor').replace("CAP={'CONTROL':.10,'PORTFOLIO09':.09,'PORTFOLIO08':.08,'PORTFOLIO06':.06}","CAP={'CONTROL':.04,'STATIC08':.08,'DYN_EARLY':None,'DYN_LATE':None}\nSTATIC_PIN={1:'980ad0e4f3379a43a90bf8d49d7f623af5233011fd20d9c5418464718f4b4eaa',2:'6951f03f687a35a497493574c01cf556b4502126a7a5012be2f24a435099e9c7'}\nSTATIC_MC={1:48.33860139818306,2:47.70717054821963}")
s=s.replace("cfg['PortfolioStressCap']==CAP[arm]","cfg['PortfolioStressCap']==.10")
s=s.replace(" assert g['attempts']==s['Orders']", " assert g['adaptiveInvalid']==0 and g['adaptiveCapCalls']>0 and .04<=g['adaptiveMinCap']<=g['adaptiveMaxCap']<=.08\n assert 0<=g['adaptiveAbove04']<=g['adaptiveCapCalls'] and 0<=g['adaptiveBelow08']<=g['adaptiveCapCalls']\n if CAP[arm] is not None:assert g['adaptiveMinCap']==g['adaptiveMaxCap']==CAP[arm]\n assert g['attempts']==s['Orders']")
s=s.replace("assert sha(p)==sha(ref)==PIN[cost] and p.read_bytes()==ref.read_bytes();worst=MC[cost]\n else:","assert sha(p)==sha(ref)==PIN[cost] and p.read_bytes()==ref.read_bytes();worst=MC[cost]\n elif arm=='STATIC08':\n  assert sha(p)==STATIC_PIN[cost];worst=STATIC_MC[cost]\n else:")
s=s.replace('Actual isolated 2020 portfolio factor','Actual isolated 2020 dynamic symbol factor').replace("'new_mc_paths':new_paths}","'new_mc_paths':new_paths,'adaptive':{k:g[k] for k in ('adaptiveCapCalls','adaptiveAbove04','adaptiveBelow08','adaptiveInvalid','adaptiveMinCap','adaptiveMaxCap')}}")
(P/'cp33_dynamic_train_audit.py').write_text(s)
for n in ('run_cp33_dynamic_train.sh','cp33_dynamic_train_audit.py'):print(n,hashlib.sha256((P/n).read_bytes()).hexdigest())

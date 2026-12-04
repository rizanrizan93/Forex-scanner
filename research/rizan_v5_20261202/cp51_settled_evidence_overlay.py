"""CP51 opt-in settled-evidence growth allocator, apply only after CP40."""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]); n=root/'native_replay'; here=Path(__file__).resolve().parent
def edit(path,a,b):
    s=path.read_text()
    assert s.count(a)==1,(path.name,a[:130],s.count(a))
    path.write_text(s.replace(a,b))
shutil.copy2(here/'CP51Allocator.cs',n/'CP51Allocator.cs')
p=n/'V5ReplayGate.cs'
edit(p,' readonly string cp33DynamicFactor;',
''' readonly string cp33DynamicFactor;
 readonly CP51Allocator? hyper=Environment.GetEnvironmentVariable("RESEARCH_CP51_HYPER")=="1"?new CP51Allocator():null;
 internal void HyperSettle(DateTime at,string symbol,double pnl,double balanceAfter)=>hyper?.Observe(at,symbol,pnl,balanceAfter);''')
edit(p,'Rizan.Portfolio.CP34BExecution.ValidateFull(cp33DynamicFactor);',
'''Rizan.Portfolio.CP34BExecution.ValidateFull(cp33DynamicFactor);
  if(hyper!=null&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||cp33DynamicFactor!="CONTROL"||fullReference||profile!="UNCAPPED40"||DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!=null))
   throw new ArgumentException("CP51_REQUIRES_UNCAPPED40_CONTROL");''')
edit(p,'double EffectiveSymbolCap(string symbol,double equity){','double EffectiveSymbolCap(string symbol,double equity,DateTime at){')
edit(p,'double cap=cp33DynamicFactor=="CONTROL"?growthConfig.SymbolStressCap:',
'double cap=hyper!=null?hyper.Cap(symbol,at,equity,authority.RiskState.Peak,authority.RiskState.Drawdown):cp33DynamicFactor=="CONTROL"?growthConfig.SymbolStressCap:')
edit(p,'EffectiveSymbolCap(symbol,v.Account.Equity)','EffectiveSymbolCap(symbol,v.Account.Equity,v.Account.At.UtcDateTime)')
edit(p,'EffectiveSymbolCap(symbol,a.Equity)','EffectiveSymbolCap(symbol,a.Equity,at)')
edit(p,'EffectiveSymbolCap(symbol,a.Equity-cost)','EffectiveSymbolCap(symbol,a.Equity-cost,at)')
edit(p,'var effective=cp33DynamicFactor=="CONTROL"?growthConfig:growthConfig with{SymbolStressCap=effectiveCap};',
'''var effective=cp33DynamicFactor=="CONTROL"&&hyper==null?growthConfig:growthConfig with{SymbolStressCap=effectiveCap};
  if(hyper!=null&&v.Account.Equity>=1000)effective=effective with{MarginCap=Math.Min(effective.MarginCap,.44)};''')
edit(p,'if(growth&&CP33EExposure.IsNew(cp33DynamicFactor)){','if(growth&&(CP33EExposure.IsNew(cp33DynamicFactor)||(hyper!=null&&a.Equity>=1000))){')
edit(p,'a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5',
'a.Margin+(double)result.Plan.IncrementalMargin>postCapital*(growth&&hyper!=null&&a.Equity>=1000?.44:.5)')
edit(p,'adaptiveMaxCap,authority.RiskState','adaptiveMaxCap,HyperEnabled=hyper!=null,HyperAudit=hyper?.Audit(),authority.RiskState')
p=n/'Replay.cs'
edit(p,'void RecordV5(Trade t){trades.Add(t);EarlyRiskPolicy.Record(t.Symbol,t.Exit,t.Pnl);}',
'void RecordV5(Trade t){trades.Add(t);EarlyRiskPolicy.Record(t.Symbol,t.Exit,t.Pnl);if(t.Origin!="SEED"&&t.AcceptedChildren>0)host.V5Gate?.HyperSettle(host.Server.TimeInUtc,t.Symbol,t.Pnl,t.BalanceAfter);}')
edit(p,'if(args.Length==1&&args[0]=="--early-risk-selftest")','if(args.Length==1&&args[0]=="--cp51-selftest"){global::Rizan.V5.CP51Allocator.SelfTest();return;}\n  if(args.Length==1&&args[0]=="--early-risk-selftest")')
print("CP51_SETTLED_EVIDENCE_OVERLAY_APPLIED")

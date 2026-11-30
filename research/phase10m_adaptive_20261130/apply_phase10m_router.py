"""Patch only the verified native research SeedController, disabled unless event directory is supplied."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1])
here=Path(__file__).resolve().parent
shutil.copyfile(here/'Phase10mPolicyRouter.cs',root/'native_replay/Phase10mPolicyRouter.cs')
p=root/'native_replay/SeedController.cs'
s=p.read_text()
def once(old,new):
 global s
 assert s.count(old)==1,(old,s.count(old))
 s=s.replace(old,new,1)
once('readonly Dictionary<int,SeedModule> modules=new();','readonly Dictionary<int,SeedModule> modules=new();readonly Phase10mPolicyRouter? policyRouter;')
once('c=SeedSettings.Current;if(c==null)return;','c=SeedSettings.Current;if(c==null)return;var phaseDir=Environment.GetEnvironmentVariable("PHASE10M_EVENTS");if(!string.IsNullOrWhiteSpace(phaseDir)){if(c.Base!=8952||!c.SeedOnly)throw new Exception("PHASE10M_REQUIRES_8952_SEED");policyRouter=new Phase10mPolicyRouter(phaseDir,Environment.GetEnvironmentVariable("PHASE10M_DECISION_LOG")??throw new Exception("PHASE10M_TRACE_REQUIRED"));}')
once('public void Enter(DateTime at){if(c==null','public void Enter(DateTime at){policyRouter?.Advance(at);if(c==null')
once('riskIndex=m.Risk;}var sym=','riskIndex=m.Risk;}if(policyRouter!=null){int pct=policyRouter.RiskPercent(at,p.Symbol,p.Side,p.Trend>>8);if(pct==0)continue;if(pct<2||pct>(Environment.GetEnvironmentVariable("PHASE10M_POLICY_V2")=="9600"?5:4))throw new Exception("PHASE10M_INVALID_RISK");riskIndex=pct-2;}var sym=')
once('Halted=halted,HandoffGate=','Halted=halted,Phase10mRouter=policyRouter?.Audit(),HandoffGate=')
p.write_text(s)
print('Optional Phase10m streaming admission overlay applied.')

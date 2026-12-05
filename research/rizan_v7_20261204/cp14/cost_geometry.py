"""CP14C opt-in observable friction/stop geometry gate; growth only."""
from pathlib import Path
import sys
root=Path(sys.argv[1])/'native_replay'
p=root/'V5ReplayGate.cs'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP14C_ANCHOR',a[:140],s.count(a))
 s=s.replace(a,b)
edit(' readonly bool cp13Recovery=',''' readonly bool cp14CostGate=Environment.GetEnvironmentVariable("RESEARCH_V7_CP14_COST_GATE")=="1";
 readonly Dictionary<string,long> cp14CostChecks=new(),cp14CostDenials=new();
 static bool CP14FrictionOK(double distance,double spread,double slip,double fee){
  if(!double.IsFinite(distance)||distance<=0||!double.IsFinite(spread)||spread<0||
     !double.IsFinite(slip)||slip<0||!double.IsFinite(fee)||fee<0)return false;
  double friction=spread+2*slip+2*fee;
  return double.IsFinite(friction)&&friction<=.25*distance;
 }
 internal static void CP14SelfTest(){
  if(!CP14FrictionOK(4,1,0,0)||CP14FrictionOK(4,1.0001,0,0)||
     !CP14FrictionOK(4,.5,.125,.125)||CP14FrictionOK(0,0,0,0)||
     CP14FrictionOK(double.NaN,0,0,0)||CP14FrictionOK(4,-1,0,0)||
     CP14FrictionOK(4,0,double.PositiveInfinity,0)||CP14FrictionOK(4,0,0,-1))
    throw new Exception("CP14_COST_GEOMETRY_SELFTEST_FAILED");
  Console.WriteLine("CP14_COST_GEOMETRY_SELFTEST_PASS");
 }
 bool CP14CostOK(string symbol,string stage,double distance,double spread,double slip,double fee){
  if(!cp14CostGate)return true;
  string key=symbol+"|"+stage;
  cp14CostChecks[key]=cp14CostChecks.GetValueOrDefault(key)+1;
  bool ok=CP14FrictionOK(distance,spread,slip,fee);
  if(!ok)cp14CostDenials[key]=cp14CostDenials.GetValueOrDefault(key)+1;
  return ok;
 }
 readonly bool cp13Recovery=''')
edit('  growthConfig.Validate();','''  growthConfig.Validate();
  if(cp14CostGate&&(!cp13Recovery||!cp06SharedHeadroom||!cp07Smooth||cp07Rotation))
   throw new ArgumentException("CP14_COST_GATE_SCOPE");''')
edit('  // A conservative pre-send buffer.','''  if(!CP14CostOK(symbol,"PREFLIGHT",nativeRiskUnit,spread,slip,fee)){preflightBlocked++;return 0;}
  // A conservative pre-send buffer.''')
edit('   double costUnit=Math.Max(0,s.Ask-s.Bid)+Math.Abs(slip)+Math.Abs(feeUnit);','''   if(growth&&!CP14CostOK(symbol,"ADMIT",distance,Math.Max(0,s.Ask-s.Bid),Math.Abs(slip),Math.Abs(feeUnit)))
    return Deny("CP14_COST_GEOMETRY");
   double costUnit=Math.Max(0,s.Ask-s.Bid)+Math.Abs(slip)+Math.Abs(feeUnit);''')
edit('cp13RecoveryPostPass,','cp13RecoveryPostPass,cp14CostGate,cp14CostChecks,cp14CostDenials,')
p.write_text(s)
p=root/'Replay.cs';s=p.read_text()
edit('if(args.Length==1&&args[0]=="--cp51-selftest")','if(args.Length==1&&args[0]=="--cp14-selftest"){V5ReplayGate.CP14SelfTest();return;}\n  if(args.Length==1&&args[0]=="--cp51-selftest")')
p.write_text(s)
print("CP14_COST_GEOMETRY_APPLIED_DEFAULT_OFF")

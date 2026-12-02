"""CP33 read-only telemetry patch against pinned CP17; no policy changes.
Apply to an isolated native_replay directory only; not production cBots.
"""
import argparse
from pathlib import Path
import shutil
GROWTH_EDITS = [
    ("public static class GrowthEnvelope {", "public sealed record EnvelopeObservation(double Requested,double Approved,double Drawdown,string Binding);\npublic static class GrowthEnvelope {"),
    ("GrowthCapacityInput r){", "GrowthCapacityInput r,Action<EnvelopeObservation>? trace=null){"),
    ("(!cfg.UncappedPositions&&r.SymbolPositions>=cfg.Slots(r.Symbol)))return 0;", "(!cfg.UncappedPositions&&r.SymbolPositions>=cfg.Slots(r.Symbol))){trace?.Invoke(new(r?.DesiredUnits??0,0,state?.Drawdown??0,\"UNSAFE_OR_POSITION_LIMIT\"));return 0;}"),
    ("if(dd>=.45)return 0;", "if(dd>=.45){trace?.Invoke(new(r.DesiredUnits,0,dd,\"DD_FREEZE\"));return 0;}"),
    ("if(!double.IsFinite(steps)||steps<1||steps>1e12)return 0;", "if(!double.IsFinite(steps)||steps<1||steps>1e12){trace?.Invoke(new(r.DesiredUnits,0,dd,\"STEP_OR_VOLUME_BOUNDS\"));return 0;}"),
    ("return volume+1e-10>=r.MinUnits&&Fits(lo)?Math.Min(volume,r.DesiredUnits):0;", "double result=volume+1e-10>=r.MinUnits&&Fits(lo)?Math.Min(volume,r.DesiredUnits):0;\n  // Diagnostic only: evaluate constraints at first rejected step. Do not feed\n  // these observations back into selection, allocation or sizing.\n  if(trace!=null){\n   var reasons=new System.Collections.Generic.List<string>();\n   if(lo<(long)steps){\n    double u=(lo+1)*r.Step,c=Math.Min(a.Balance,a.Equity-u*r.EntryCostPerUnit);\n    if(c<=0)reasons.Add(\"NO_POST_COST_CAPITAL\");\n    if((r.SymbolOpenRisk+u*r.RiskPerUnit)*cfg.Stress>c*cfg.SymbolStressCap*scale+1e-10)reasons.Add(\"SYMBOL_RISK\");\n    if((a.OpenRisk+a.ReservedRisk+u*r.RiskPerUnit)*cfg.Stress>c*cfg.PortfolioStressCap*scale+1e-10)reasons.Add(\"PORTFOLIO_RISK\");\n    if(a.Margin+a.ReservedMargin+u*r.MarginPerUnit>c*cfg.MarginCap*scale+1e-10)reasons.Add(\"MARGIN\");\n   }else reasons.Add(r.MaxUnits<r.DesiredUnits?\"BROKER_MAX_VOLUME\":\"DESIRED_OR_STEP\");\n   if(volume+1e-10<r.MinUnits)reasons.Add(\"MIN_VOLUME\");\n   if(reasons.Count==0)reasons.Add(\"UNCLASSIFIED\");\n   trace(new(r.DesiredUnits,result,dd,string.Join(\"+\",reasons)));\n  }\n  return result;"),
]
GATE_EDITS = [
    ("readonly Dictionary<string,long> denied=new();", "readonly Dictionary<string,long> denied=new();\n readonly bool cp33Trace=Environment.GetEnvironmentVariable(\"RESEARCH_CP33_TELEMETRY\")==\"1\";\n sealed class EnvelopeAggregate {\n  public long Calls{get;set;} public long Blocked{get;set;} public long Reduced{get;set;}\n  public double RequestedUnits{get;set;} public double ApprovedUnits{get;set;}\n }\n readonly Dictionary<string,EnvelopeAggregate> cp33Envelope=new();\n readonly Dictionary<string,long> cp33Admission=new();\n string cp33Context=\"\";\n void TraceEnvelope(string stage,string symbol,DateTimeOffset at,EnvelopeObservation o){\n  string band=o.Drawdown<.20?\"DD00_20\":o.Drawdown<.30?\"DD20_30\":o.Drawdown<.45?\"DD30_45\":\"DD45_PLUS\";\n  string key=stage+\"|\"+symbol+\"|\"+at.ToString(\"yyyy-MM\",CultureInfo.InvariantCulture)+\"|\"+band+\"|\"+o.Binding;\n  if(!cp33Envelope.TryGetValue(key,out var a))cp33Envelope[key]=a=new();\n  a.Calls++;if(o.Approved<=0)a.Blocked++;else if(o.Approved<o.Requested-1e-8)a.Reduced++;\n  if(double.IsFinite(o.Requested)&&o.Requested>=0)a.RequestedUnits+=o.Requested;\n  if(double.IsFinite(o.Approved)&&o.Approved>=0)a.ApprovedUnits+=o.Approved;\n }\n void TraceAdmission(string reason){if(!cp33Trace)return;string key=cp33Context+\"|\"+reason;cp33Admission[key]=cp33Admission.GetValueOrDefault(key)+1;}"),
    ("denied[reason]=denied.GetValueOrDefault(reason)+1;return false;", "denied[reason]=denied.GetValueOrDefault(reason)+1;TraceAdmission(reason);return false;"),
    ("double riskUnit,double costUnit,double feeFactor){", "double riskUnit,double costUnit,double feeFactor,string stage=\"ADMIT\"){"),
    ("positions.Count(p=>p.SymbolName==symbol)));", "positions.Count(p=>p.SymbolName==symbol)),cp33Trace?o=>TraceEnvelope(stage,symbol,v.Account.At,o):null);"),
    ("symbol,desired,step,riskUnit,costUnit,feeFactor);", "symbol,desired,step,riskUnit,costUnit,feeFactor,\"PREFLIGHT\");"),
    ("attempts++;", "attempts++;if(cp33Trace)cp33Context=symbol+\"|\"+at.ToString(\"yyyy-MM\",CultureInfo.InvariantCulture)+\"|\"+(label.StartsWith(\"RZSEED|\",StringComparison.Ordinal)?\"SEED\":\"GROWTH\");TraceAdmission(\"ATTEMPT\");"),
    ("admittedVolume=volume;if(volume<requestedVolume)resized++;", "admittedVolume=volume;if(volume<requestedVolume)resized++;TraceAdmission(\"ADMITTED\");"),
    ("accepted++;", "accepted++;TraceAdmission(\"VISIBLE_FILL\");"),
    ("preflightBlocked,denied,authority.RiskState", "preflightBlocked,denied,cp33Trace,cp33Envelope,cp33Admission,authority.RiskState"),
]
FIXTURE = "\n// CP33 telemetry observer must preserve bitwise volume and execute once per call.\nvar cp33Random=new Random(3302026);\nint cp33Before=checks;\nfor(int i=0;i<20000;i++){\n double eq=10000*(.40+.7*cp33Random.NextDouble()),risk=700*cp33Random.NextDouble(),sr=risk*cp33Random.NextDouble();\n var cp33Account=A(eq,5000*cp33Random.NextDouble(),risk,p:cp33Random.Next(0,100));\n var rr=new GrowthCapacityInput(\"XAUUSD\",cp33Random.Next(1,200),1,100,1,1+20*cp33Random.NextDouble(),.1+cp33Random.NextDouble(),.1+3*cp33Random.NextDouble(),sr,0);\n EnvelopeObservation? ob=null;int n=0;\n double x=GrowthEnvelope.Size(uc,cp33Account,gs,rr);\n double y=GrowthEnvelope.Size(uc,cp33Account,gs,rr,o=>{ob=o;n++;});\n Check(BitConverter.DoubleToInt64Bits(x)==BitConverter.DoubleToInt64Bits(y),\"CP33 telemetry bitwise sizing\");\n Check(n==1&&ob!=null&&ob.Approved==y&&!string.IsNullOrWhiteSpace(ob.Binding),\"CP33 telemetry once and classified\");\n}\nEnvelopeObservation? cp33Obs=null;\nGrowthEnvelope.Size(uc,A(),gs,gi,o=>cp33Obs=o);\nCheck(cp33Obs!=null&&cp33Obs.Binding.Contains(\"SYMBOL_RISK\"),\"CP33 symbol risk binding\");\nGrowthEnvelope.Size(uc,A(m:5000),gs,gi,o=>cp33Obs=o);\nCheck(cp33Obs!=null&&cp33Obs.Binding.Contains(\"MARGIN\"),\"CP33 margin binding\");\nGrowthEnvelope.Size(uc,A(e:5400),gs,gi,o=>cp33Obs=o);\nCheck(cp33Obs!=null&&cp33Obs.Binding.Contains(\"DD_FREEZE\"),\"CP33 freeze binding\");\nConsole.WriteLine($\"PASS CP33 telemetry fixture assertions={checks-cp33Before} randomized=20000\");\n"

def patch(path, edits):
    text = path.read_text()
    for old,new in edits:
        if text.count(old)!=1:
            raise ValueError(f"{path}: expected unique anchor {old[:100]!r}, found {text.count(old)}")
        text=text.replace(old,new)
    path.write_text(text)

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("native_replay",type=Path)
    p.add_argument("--fixture-project",type=Path)
    a=p.parse_args()
    patch(a.native_replay/"GrowthEnvelope.cs",GROWTH_EDITS)
    patch(a.native_replay/"V5ReplayGate.cs",GATE_EDITS)
    if a.fixture_project:
        shutil.copy2(a.native_replay/"GrowthEnvelope.cs",a.fixture_project/"GrowthEnvelope.cs")
        with (a.fixture_project/"Program.cs").open("a") as f:f.write(FIXTURE)
    print("CP33_TELEMETRY_PATCH_APPLIED")

"""CP34A research overlay. Apply after CP33E; fail on any source anchor drift."""
import argparse,shutil
from pathlib import Path
HELPER="using System;\nnamespace Rizan.V5;\n// Research-only projected stress floor; no peak reset or calendar input.\npublic static class CP34AHeadroom {\n public static bool Fits(double peak,double equity,double entryCost,double openRisk,double proposedRisk,double stress){\n  if(!double.IsFinite(peak)||peak<=0||!double.IsFinite(equity)||equity<=0||\n     !double.IsFinite(entryCost)||entryCost<0||!double.IsFinite(openRisk)||openRisk<0||\n     !double.IsFinite(proposedRisk)||proposedRisk<0||!double.IsFinite(stress)||stress<1)return false;\n  double post=equity-entryCost-stress*(openRisk+proposedRisk);\n  return double.IsFinite(post)&&post>=.55*Math.Max(peak,equity);\n }\n}\n"
FIXTURE="\nint cp34aBefore=checks;\nCheck(CP34AHeadroom.Fits(10000,5600,0,0,50,1.5),\"CP34A safe stress\");\nCheck(!CP34AHeadroom.Fits(10000,5600,0,0,100,1.5),\"CP34A unsafe stress\");\nCheck(!CP34AHeadroom.Fits(10000,5600,0,100,0,1.5),\"CP34A includes existing risk\");\nCheck(!CP34AHeadroom.Fits(10000,5600,101,0,0,1.5),\"CP34A includes entry cost\");\nCheck(!CP34AHeadroom.Fits(10000,double.NaN,0,0,0,1.5),\"CP34A invalid equity\");\nCheck(!CP34AHeadroom.Fits(0,5600,0,0,0,1.5),\"CP34A invalid peak\");\nCheck(!CP34AHeadroom.Fits(10000,5600,-1,0,0,1.5),\"CP34A invalid cost\");\nCheck(!CP34AHeadroom.Fits(10000,5600,0,0,-1,1.5),\"CP34A invalid risk\");\nvar cp34aRng=new Random(34122026);\nvar cp34aCfg=new GrowthSlotConfig(SymbolStressCap:.08,UncappedPositions:true);\nfor(int i=0;i<20000;i++){\n double e=10000*(.551+.449*cp34aRng.NextDouble()),m=cp34aRng.Next(0,3000),risk=cp34aRng.Next(0,500),sr=risk*cp34aRng.NextDouble();\n var a=A(e,m,risk,p:50);var rs=new RiskState(10000,Math.Max(0,1-e/10000),false,t);\n var req=new GrowthCapacityInput(\"XAUUSD\",100,1,100,1,10,.1,.2,sr,25);\n double baseline=GrowthEnvelope.Size(cp34aCfg,a,rs,req),guard=GrowthEnvelope.Size(cp34aCfg,a,rs,req,true);\n Check(guard>=0&&guard<=baseline,\"CP34A no loosening\");\n if(guard>0)Check(CP34AHeadroom.Fits(rs.Peak,a.Equity,guard*req.EntryCostPerUnit,a.OpenRisk+a.ReservedRisk,guard*req.RiskPerUnit,cp34aCfg.Stress),\"CP34A positive size fits\");\n double r0=500*cp34aRng.NextDouble(),r1=r0+100;\n Check(!CP34AHeadroom.Fits(10000,e,2,risk,r1,1.5)||CP34AHeadroom.Fits(10000,e,2,risk,r0,1.5),\"CP34A monotone risk\");\n}\nConsole.WriteLine($\"PASS CP34A headroom assertions={checks-cp34aBefore}\");\n"
GROWTH_EDITS=[
  [
    "RiskState state,GrowthCapacityInput r){",
    "RiskState state,GrowthCapacityInput r,bool protectFreezeHeadroom=false){"
  ],
  [
    "a.Margin+a.ReservedMargin+u*r.MarginPerUnit<=c*cfg.MarginCap*scale+1e-10;",
    "a.Margin+a.ReservedMargin+u*r.MarginPerUnit<=c*cfg.MarginCap*scale+1e-10&&\n    (!protectFreezeHeadroom||CP34AHeadroom.Fits(state.Peak,a.Equity,u*r.EntryCostPerUnit,a.OpenRisk+a.ReservedRisk,u*r.RiskPerUnit,cfg.Stress));"
  ]
]
GATE_EDITS=[
  [
    " readonly string cp33DynamicFactor;",
    " readonly string cp33DynamicFactor;\n readonly bool cp34aHeadroom;"
  ],
  [
    "  cp33DynamicFactor=CP33DynamicSymbol.Parse(Environment.GetEnvironmentVariable(\"RESEARCH_CP33_DYNAMIC_SYMBOL\"));",
    "  cp33DynamicFactor=CP33DynamicSymbol.Parse(Environment.GetEnvironmentVariable(\"RESEARCH_CP33_DYNAMIC_SYMBOL\"));\n  string headroomMode=Environment.GetEnvironmentVariable(\"RESEARCH_CP34A_HEADROOM\")??\"0\";\n  cp34aHeadroom=headroomMode switch{\"0\"=>false,\"1\"=>true,_=>throw new ArgumentException(\"UNREGISTERED_CP34A_HEADROOM\")};\n  if(cp34aHeadroom&&(!Enabled||!GrowthEnabled||!DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable(\"RESEARCH_ENTRY_MARGIN\")!=\"0.40\"||(cp33DynamicFactor!=\"STATIC08\"&&cp33DynamicFactor!=\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\")))throw new ArgumentException(\"CP34A_REQUIRES_ISOLATED_PREREGISTERED_ARM\");"
  ],
  [
    "positions.Count(p=>p.SymbolName==symbol)));",
    "positions.Count(p=>p.SymbolName==symbol)),cp34aHeadroom);"
  ],
  [
    "   if(postCapital<=0||a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5||",
    "   if(growth&&cp34aHeadroom&&!CP34AHeadroom.Fits(authority.RiskState.Peak,a.Equity,cost,v.Account.OpenRisk+v.Account.ReservedRisk,(double)result.Plan.Risk,1.5)){\n    authority.ConfirmRejected(id,false);return Deny(\"CP34A_POST_COST_HEADROOM\");\n   }\n   if(postCapital<=0||a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5||"
  ]
]
def replace(s,edits):
 for old,new in edits:
  if s.count(old)!=1:raise ValueError(("CP34A_ANCHOR",old[:100],s.count(old)))
  s=s.replace(old,new)
 return s
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);p.add_argument("--fixture-project",type=Path,required=True);a=p.parse_args()
 g=a.native_replay/"GrowthEnvelope.cs";f=a.native_replay/"V5ReplayGate.cs"
 growth=replace(g.read_text(),GROWTH_EDITS);gate=replace(f.read_text(),GATE_EDITS)
 g.write_text(growth);f.write_text(gate);shutil.copy2(g,a.fixture_project/g.name)
 h=a.native_replay/"CP34AHeadroom.cs";h.write_text(HELPER);shutil.copy2(h,a.fixture_project/h.name)
 with (a.fixture_project/"Program.cs").open("a") as out:out.write(FIXTURE)
 print("CP34A_HEADROOM_PATCH_APPLIED")

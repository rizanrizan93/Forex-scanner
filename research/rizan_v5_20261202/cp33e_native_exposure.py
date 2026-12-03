"""Layer after cp33_dynamic_symbol.py, before publish. Fail on any anchor drift."""
import argparse, shutil
from pathlib import Path
SOURCE = "using System;\nnamespace Rizan.V5;\n// Research-only, pure current-mark allocation. No historical/calendar input.\npublic static class CP33EExposure {\n public static bool IsNew(string mode)=>mode is \"STATIC06_MARGIN40\" or \"STATIC07_MARGIN40\" or \"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\";\n public static double Cap(string mode,string symbol,double peak,double authorityDd,double equity){\n  if(!IsNew(mode))throw new ArgumentException(\"UNREGISTERED_CP33E_MODE\");\n  if(symbol is not (\"XAUUSD\" or \"EURUSD\" or \"BTCUSD\"))throw new ArgumentException(\"UNKNOWN_CP33E_SYMBOL\");\n  if(!double.IsFinite(peak)||peak<=0||!double.IsFinite(authorityDd)||authorityDd<0||authorityDd>1||!double.IsFinite(equity)||equity<=0)return 0;\n  if(mode==\"STATIC06_MARGIN40\")return .06;\n  if(mode==\"STATIC07_MARGIN40\")return .07;\n  if(symbol!=\"XAUUSD\")return .04;\n  double dd=Math.Max(authorityDd,Math.Max(0,1-equity/peak));\n  return Math.Clamp(.08-.04*Math.Clamp((dd-.05)/.20,0,1),.04,.08);\n }\n}\n"
FIXTURE = "\nint cp33eBefore=checks;\nforeach(var cp33eMode in new[]{\"STATIC06_MARGIN40\",\"STATIC07_MARGIN40\",\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\"}){\n foreach(var cp33eSymbol in new[]{\"XAUUSD\",\"EURUSD\",\"BTCUSD\"}){\n  double cp33ePrev=.08;\n  for(int i=0;i<10000;i++){\n   double dd=i/10000d,e=10000*(1-dd);\n   double q=CP33EExposure.Cap(cp33eMode,cp33eSymbol,10000,dd,e);\n   Check(q>=.04&&q<=.08&&q<=cp33ePrev+1e-12,\"CP33E bounds monotone\");\n   Check(Math.Abs(q-CP33EExposure.Cap(cp33eMode,cp33eSymbol,10000,0,e))<1e-12,\"CP33E marked DD parity\");\n   if(cp33eMode==\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\"&&cp33eSymbol!=\"XAUUSD\")Check(q==.04,\"CP33E isolate XAU\");\n   cp33ePrev=q;\n  }\n  Check(CP33EExposure.Cap(cp33eMode,cp33eSymbol,10000,0,double.NaN)==0,\"CP33E invalid equity\");\n  Check(CP33EExposure.Cap(cp33eMode,cp33eSymbol,0,0,10000)==0,\"CP33E invalid peak\");\n  Check(CP33EExposure.Cap(cp33eMode,cp33eSymbol,10000,1.1,10000)==0,\"CP33E invalid DD\");\n }\n}\nCheck(CP33EExposure.Cap(\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\",\"XAUUSD\",10000,0,10000)==.08,\"CP33E peak\");\nCheck(Math.Abs(CP33EExposure.Cap(\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\",\"XAUUSD\",10000,.15,10000)-.06)<1e-12,\"CP33E midpoint\");\nCheck(CP33EExposure.Cap(\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\",\"XAUUSD\",10000,.25,7500)==.04,\"CP33E floor\");\nReject(()=>CP33EExposure.Cap(\"BAD\",\"XAUUSD\",10000,0,10000),\"CP33E unknown mode\");\nConsole.WriteLine($\"PASS CP33E exposure assertions={checks-cp33eBefore}\");\n"
EDITS = [
  [
    "  \"DYN_EARLY\"=>\"DYN_EARLY\",\"DYN_LATE\"=>\"DYN_LATE\",",
    "  \"DYN_EARLY\"=>\"DYN_EARLY\",\"DYN_LATE\"=>\"DYN_LATE\",\n  \"STATIC06_MARGIN40\"=>\"STATIC06_MARGIN40\",\"STATIC07_MARGIN40\"=>\"STATIC07_MARGIN40\",\n  \"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\"=>\"XAU_ONLY_ADAPTIVE_CAP_MARGIN40\","
  ],
  [
    "double EffectiveSymbolCap(double equity){",
    "double EffectiveSymbolCap(string symbol,double equity){"
  ],
  [
    "double cap=cp33DynamicFactor==\"CONTROL\"?growthConfig.SymbolStressCap:CP33DynamicSymbol.Cap(cp33DynamicFactor,authority.RiskState,equity);",
    "double cap=cp33DynamicFactor==\"CONTROL\"?growthConfig.SymbolStressCap:CP33EExposure.IsNew(cp33DynamicFactor)?CP33EExposure.Cap(cp33DynamicFactor,symbol,authority.RiskState.Peak,authority.RiskState.Drawdown,equity):CP33DynamicSymbol.Cap(cp33DynamicFactor,authority.RiskState,equity);"
  ],
  [
    "EffectiveSymbolCap(v.Account.Equity)",
    "EffectiveSymbolCap(symbol,v.Account.Equity)"
  ],
  [
    "EffectiveSymbolCap(a.Equity)",
    "EffectiveSymbolCap(symbol,a.Equity)"
  ],
  [
    "  // The authority uses original .06 basket limit regardless of effective symbol cap.",
    "  if(CP33EExposure.IsNew(cp33DynamicFactor)&&(!DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable(\"RESEARCH_ENTRY_MARGIN\")!=\"0.40\"))throw new ArgumentException(\"CP33E_REQUIRES_ISOLATED_MARGIN40\");\n  // The authority uses original .06 basket limit regardless of effective symbol cap."
  ],
  [
    "   var v=View(now,a,positions,symbols,pending,feeFactor);\n   if(postCapital<=0",
    "   var v=View(now,a,positions,symbols,pending,feeFactor);\n   if(growth&&CP33EExposure.IsNew(cp33DynamicFactor)){\n    double postCap=EffectiveSymbolCap(symbol,a.Equity-cost);\n    double symbolRisk=positions.Where(p=>p.SymbolName==symbol).Sum(p=>PositionRisk(p,symbols,feeFactor));\n    if(postCap<=0||postCapital<=0||!double.IsFinite(symbolRisk)||(symbolRisk+(double)result.Plan.Risk)*1.5>postCapital*postCap){\n     authority.ConfirmRejected(id,false);return Deny(\"CP33E_POST_COST_SYMBOL_STRESS\");\n    }\n    cap=postCap;\n   }\n   if(postCapital<=0"
  ]
]
def edit(s, old, new):
    if s.count(old)!=1: raise ValueError(("CP33E_ANCHOR",old[:100],s.count(old)))
    return s.replace(old,new)
if __name__=="__main__":
    p=argparse.ArgumentParser(); p.add_argument("native_replay",type=Path); p.add_argument("--fixture-project",type=Path,required=True); a=p.parse_args()
    h=a.native_replay/"CP33DynamicSymbol.cs"; f=a.native_replay/"V5ReplayGate.cs"
    helper=edit(h.read_text(),*EDITS[0]); gate=f.read_text()
    for old,new in EDITS[1:]: gate=edit(gate,old,new)
    h.write_text(helper);f.write_text(gate);shutil.copy2(h,a.fixture_project/h.name)
    z=a.native_replay/"CP33EExposure.cs";z.write_text(SOURCE);shutil.copy2(z,a.fixture_project/z.name)
    with (a.fixture_project/"Program.cs").open("a") as out:out.write(FIXTURE)
    print("CP33E_PATCH_APPLIED")

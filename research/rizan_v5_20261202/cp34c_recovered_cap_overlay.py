"""CP34C research-only recovered exposure cap. Apply after CP34B trace overlay."""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(p,a,b,n=1):
 s=p.read_text()
 if s.count(a)!=n:raise ValueError(("CP34C_ANCHOR",p.name,a[:100],s.count(a),n))
 p.write_text(s.replace(a,b))
p=root/'native_replay/CP34BExecution.cs'
edit(p,' internal static bool IsRecovered(string origin)', ''' internal static double ParseCap(string mode)=>mode switch{"BASE"=>.025,"HALF"=>.0125,"LOW"=>.005,_=>throw new ArgumentException("INVALID_CP34C_CAP")};
 internal static string CapMode=>Environment.GetEnvironmentVariable("RESEARCH_CP34C_RECOVERED_CAP")??"BASE";
 internal static void ValidateCap(){_ = ParseCap(CapMode);if(CapMode!="BASE"&&!Enabled)throw new ArgumentException("CP34C_REQUIRES_RECOVERED_ENABLED");}
 internal static double ApplyCap(string origin,double existing,double cap)=>IsRecovered(origin)?Math.Min(existing,cap):existing;
 internal static double Limit(string origin,double existing)=>IsRecovered(origin)?ApplyCap(origin,existing,ParseCap(CapMode)):existing;
 internal static bool IsRecovered(string origin)''')
edit(p,' internal static void SelfTest(){',''' internal static void SelfTest(){
  int cp34cChecks=0;
  foreach(string origin in new[]{"CP34B_SWEEP20","CP34B_EMA20","CP34B_COMPRESS24","INCUMBENT","BTC_H4_BULL_COMPRESS32"})
   foreach(string mode in new[]{"BASE","HALF","LOW"})
    for(int i=0;i<=1000;i++){
     double original=i*.0001,cap=ParseCap(mode),v=ApplyCap(origin,original,cap);
     if(v<0||v>original||(IsRecovered(origin)?v!=Math.Min(original,cap):v!=original))throw new Exception("CP34C_CAP_FIXTURE");
     cp34cChecks++;
    }
  try{ParseCap("unknown");throw new InvalidOperationException("CP34C_BAD_CAP_ACCEPTED");}catch(ArgumentException){}
  Console.WriteLine($"PASS CP34C cap monotonic and incumbent isolation checks={cp34cChecks}");''')
p=root/'native_replay/ResearchBtc.cs'
edit(p,'if(CP34BExecution.Enabled){','CP34BExecution.ValidateCap();\n  if(CP34BExecution.Enabled){')
p=root/'source/BtcEngine.cs'
edit(p,'risk=EntryFamilies.IsAdded(s.Origin)?Math.Min(risk,.025):risk;', 'risk=EntryFamilies.IsAdded(s.Origin)?Math.Min(risk,.025):risk;risk=CP34BExecution.Limit(s.Origin,risk);')
edit(p,'double BatchRiskFraction=>(EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchRisk,.025):RP.C.BtcBatchRisk)*_earlyRiskFactor;', 'double BatchRiskFraction=>CP34BExecution.Limit(state.EntryOrigin,EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchRisk,.025):RP.C.BtcBatchRisk)*_earlyRiskFactor;')
edit(p,'double BatchMarginFraction=>(EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin)*_earlyRiskFactor;', 'double BatchMarginFraction=>CP34BExecution.Limit(state.EntryOrigin,EntryFamilies.IsAdded(state.EntryOrigin)?Math.Min(RP.C.BtcBatchMargin,.025):RP.C.BtcBatchMargin)*_earlyRiskFactor;')
print("CP34C_RECOVERED_CAP_OVERLAY_APPLIED")

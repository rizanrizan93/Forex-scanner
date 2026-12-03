"""CP37 full continuous reference opt-in; isolated research only.
Preserve original STATIC08 contract; explicitly enumerate three challenger arms.
Apply after CP33E/CP34A/CP34B/CP34C/CP36 overlays in temporary native tree.
"""
from pathlib import Path
import sys
root=Path(sys.argv[1])
def edit(p,a,b):
 s=p.read_text()
 if s.count(a)!=1:raise ValueError(("CP37_ANCHOR",p.name,a[:160],s.count(a)))
 p.write_text(s.replace(a,b))
p=root/'native_replay/CP34BExecution.cs'
edit(p,' internal static bool Enabled {',''' internal static string FullMode {
  get {var x=Environment.GetEnvironmentVariable("RESEARCH_CP37_FULL")??"OFF";
   return x switch{"OFF"=>"OFF","STATIC08"=>"STATIC08","STATIC08_LOW"=>"STATIC08_LOW","ACCEL10"=>"ACCEL10","ACCEL10_FAST"=>"ACCEL10_FAST",_=>throw new ArgumentException("UNREGISTERED_CP37_FULL_MODE")};}
 }
 internal static bool FullReference=>FullMode!="OFF";
 internal static bool FullRecovered=>FullMode=="STATIC08_LOW";
 internal static void ValidateFull(string dynamicMode){
  if(!FullReference)return;
  string expected=FullMode=="STATIC08_LOW"?"STATIC08":FullMode;
  if(global::Rizan.V5.DiagnosticWallet.Enabled||global::Period.StartYear!=2012||global::SeedSettings.LastYear!=2026||global::SeedSettings.Current==null||
     Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40"||dynamicMode!=expected||Enabled!=FullRecovered||
     CapMode!=(FullRecovered?"LOW":"BASE")||Environment.GetEnvironmentVariable("RESEARCH_CP34A_HEADROOM")=="1")
     throw new ArgumentException("CP37_FULL_REFERENCE_SCOPE");
 }
 internal static bool Enabled {''')
p=root/'native_replay/V5ReplayGate.cs'
edit(p,'  if(cp33DynamicFactor!="CONTROL"&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||','''  bool fullReference=Rizan.Portfolio.CP34BExecution.FullReference;
  Rizan.Portfolio.CP34BExecution.ValidateFull(cp33DynamicFactor);
  if(cp33DynamicFactor!="CONTROL"&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||''')
edit(p,'growthConfig.PositionLimit.HasValue||!DiagnosticWallet.Enabled))','growthConfig.PositionLimit.HasValue||(!DiagnosticWallet.Enabled&&!fullReference)))')
edit(p,'CP33EExposure.IsNew(cp33DynamicFactor)&&(!DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40")','CP33EExposure.IsNew(cp33DynamicFactor)&&((!DiagnosticWallet.Enabled&&!fullReference)||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40")')
p=root/'native_replay/ResearchBtc.cs'
edit(p,'static class ResearchBtc {','''static class ResearchBtc {
 static Dictionary<DateTime,BtcSignal> cp37Recovered=new();
 public static Dictionary<DateTime,BtcSignal> CP37Merge(Dictionary<DateTime,BtcSignal> primary){
  if(!CP34BExecution.FullRecovered)return primary;
  int added=0,collision=0;
  foreach(var pair in cp37Recovered)if(primary.TryAdd(pair.Key,pair.Value))added++;else collision++;
  Console.WriteLine($"CP37_LATE_MERGE added={added} collision={collision}");
  return primary;
 }''')
edit(p,'if(!global::Rizan.V5.DiagnosticWallet.Enabled||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled)','if((!global::Rizan.V5.DiagnosticWallet.Enabled&&!CP34BExecution.FullRecovered)||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled)')
edit(p,'if(primary.TryAdd(at,new(at,s.Side,atr,data.Rows[i-1].Close,origin)))added++;else busyTimestamp++;','''if(CP34BExecution.FullRecovered){
     if(cp37Recovered.TryAdd(at,new(at,s.Side,atr,data.Rows[i-1].Close,origin)))added++;else busyTimestamp++;
    }else if(primary.TryAdd(at,new(at,s.Side,atr,data.Rows[i-1].Close,origin)))added++;else busyTimestamp++;''')
p=root/'native_replay/Replay.cs'
edit(p,'var selectedBtc=profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape;','var selectedBtc=profile.AddBtcBullCompression?ResearchBtc.MergeCompression(btape,btcCompression):btape;\n selectedBtc=ResearchBtc.CP37Merge(selectedBtc);')
print("CP37_NARROW_FULL_REFERENCE_OVERLAY_APPLIED")

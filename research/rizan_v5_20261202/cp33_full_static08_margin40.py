"""Narrow opt-in continuous research reference. All actual admission checks unchanged."""
import argparse
from pathlib import Path
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);a=p.parse_args()
 f=a.native_replay/"V5ReplayGate.cs";s=f.read_text()
 anchor='  if(cp33DynamicFactor!="CONTROL"&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||'
 new='''  bool fullReference=Environment.GetEnvironmentVariable("RESEARCH_CP33_FULL_STATIC08_MARGIN40")=="1";
  if(fullReference&&(cp33DynamicFactor!="STATIC08"||DiagnosticWallet.Enabled||
     Period.StartYear!=2012||SeedSettings.LastYear!=2026||SeedSettings.Current==null||
     Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40"))
    throw new ArgumentException("INVALID_FULL_STATIC08_MARGIN40_REFERENCE");
  if(cp33DynamicFactor!="CONTROL"&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||'''
 old='growthConfig.PositionLimit.HasValue||!DiagnosticWallet.Enabled))'
 assert s.count(anchor)==1 and s.count(old)==1
 s=s.replace(anchor,new).replace(old,'growthConfig.PositionLimit.HasValue||(!DiagnosticWallet.Enabled&&!fullReference)))')
 f.write_text(s)
 print("CP33_FULL_STATIC08_MARGIN40_REFERENCE_GUARD_APPLIED")

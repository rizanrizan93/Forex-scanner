#!/usr/bin/env python3
"""F4J isolated G retention. Keep a productive G incumbent if BOTH recent
paired returns remain positive. No extra threshold; no change to I/X/M.
Pilot-informed research only; no production or calendar routing.
"""
import argparse
from pathlib import Path
def apply(root):
    p=root/"native_replay/Cp220GrowthSelector.cs"
    s=p.read_text()
    def edit(a,b):
        nonlocal s
        if s.count(a)!=1: raise ValueError(f"expected one anchor: {a[:120]}")
        s=s.replace(a,b,1)
    edit(' bool BootstrapG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_G_BOOTSTRAP")=="1";',
         ''' bool BootstrapG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_G_BOOTSTRAP")=="1";
 static bool RetainProductiveG=>Environment.GetEnvironmentVariable("RESEARCH_CP220F4_RETAIN_G")=="1";
 static bool RetentionBlock(string current,Score active,bool enabled)=>enabled&&current=="G"&&
    active.RecentN>0&&active.RecentS>0&&active.DD<.60;''')
    edit('  if(BootstrapG&&(!Enabled||!GrowthAllEnabled||FixedGrowthAll))',
         '''  if(RetainProductiveG&&(!Enabled||!GrowthAllEnabled||!BootstrapG||FixedGrowthAll))throw new Exception("CP220F4J_REQUIRES_G_BOOTSTRAP");
  if(BootstrapG&&(!Enabled||!GrowthAllEnabled||FixedGrowthAll))''')
    edit('var active=a.FirstOrDefault(s=>s.Mode==current);if(active==null)return current;',
         'var active=a.FirstOrDefault(s=>s.Mode==current);if(active==null||RetentionBlock(current,active,RetainProductiveG))return current;')
    edit('FixedGrowthAll,BootstrapG,','FixedGrowthAll,BootstrapG,RetainProductiveG,')
    edit('  Console.WriteLine("CP220F PASS "+c+" fixtures");','''  var retentionG=new Score("G",.10,.10,.05,.04,.10,100,100,t.AddDays(-1),14);
  T(RetentionBlock("G",retentionG,true),"F4J retains paired positive G");
  T(!RetentionBlock("G",retentionG with{RecentS=-.01},true),"F4J permits exit on paired weakness");
  T(!RetentionBlock("G",retentionG with{DD=.60},true),"F4J does not retain critical DD");
  T(!RetentionBlock("I",retentionG,true),"F4J does not alter I/X/M");
  T(!RetentionBlock("G",retentionG,false),"F4J disabled preserves selector");
  Console.WriteLine("CP220F PASS "+c+" fixtures");''')
    p.write_text(s)
if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("source",type=Path)
    apply(p.parse_args().source)

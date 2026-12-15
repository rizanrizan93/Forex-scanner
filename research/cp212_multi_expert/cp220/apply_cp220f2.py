#!/usr/bin/env python3
"""CP220F2: same selector, exact one-factor wallet comparability at all equity scales.
Keep F runtime unchanged. No adjustment to donor geometry, scoring, DD or dwell."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/"native_replay/Cp220GrowthSelector.cs"
s=p.read_text()
a="if(wallet<1000&&(f.N<wallet*.25||f.N>wallet*4||f.S<wallet*.25||f.S>wallet*4))continue;"
b="if((Environment.GetEnvironmentVariable(\"RESEARCH_CP220F_MATCH_ALL\")==\"1\"||wallet<1000)&&(f.N<wallet*.25||f.N>wallet*4||f.S<wallet*.25||f.S>wallet*4))continue;"
assert s.count(a)==1;s=s.replace(a,b)
a='Console.WriteLine("CP220F PASS "+c+" fixtures");'
b='''var saved=Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL");
  try{
   Environment.SetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL","1");
   var q=Scores(p,t,100000);
   T(q.Length==0,"all-scale wallet mismatch");
   T(Best("M",q)=="M","preserve active expert when all shadow wallets incompatible");
  }finally{Environment.SetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL",saved);}
  Console.WriteLine("CP220F PASS "+c+" fixtures");'''
assert s.count(a)==1;s=s.replace(a,b)
a='new{Enabled,Mode,Hash=hash,Evaluations=evaluates,'
b='new{Enabled,Mode,MatchAll=Environment.GetEnvironmentVariable("RESEARCH_CP220F_MATCH_ALL")=="1",Hash=hash,Evaluations=evaluates,'
assert s.count(a)==1;s=s.replace(a,b)
p.write_text(s)
print("CP220F2 all-scale wallet comparability applied")

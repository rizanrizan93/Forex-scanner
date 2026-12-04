"""V7: one-factor diagnostic on the exact frozen V4 Seed, not prospective.
Use only the already implemented STATIC08_FAST10 policy in the V4 descendant.
No risk authority bypass, no new entry/exit logic, no LIVE changes.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/CP34BExecution.cs'
s=p.read_text()
a='''  if(FullMode=="STATIC08_FAST10"&&(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!="1"||
       global::SeedSettings.Current?.Base!=40040||global::SeedSettings.Current?.HandoffGate!="D1_756"))
    throw new ArgumentException("CP40_REQUIRES_FRESH_PROSPECTIVE_SEED");'''
b='''  if(FullMode=="STATIC08_FAST10"){
   if(Environment.GetEnvironmentVariable("RESEARCH_V7_FROZEN_DIAGNOSTIC")=="1"){
    string HashFile(string p){using var f=System.IO.File.OpenRead(p);return Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(f)).ToLowerInvariant();}
    string profile=Environment.GetEnvironmentVariable("RESEARCH_CONFIGS")??throw new ArgumentException("V7_PROFILE_REQUIRED");
    string seed=Environment.GetEnvironmentVariable("SEED_DATA")??throw new ArgumentException("V7_SEED_REQUIRED");
    if(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!=null||
       global::SeedSettings.Current?.Base!=10512||global::SeedSettings.Current?.HandoffGate!="D1_756"||
       HashFile(profile)!="a423771dbf12cec790c864a9e41a66a7636388ec6eed79b09486ba28a4283748"||
       HashFile(System.IO.Path.Combine(seed,"base10512_symbol0.bin"))!="4afa823b6d468025bb4354d77a42956f45cafc4491067580b6762e5c2f389688"||
       HashFile(System.IO.Path.Combine(seed,"base10512_symbol1.bin"))!="a4841e5758b729962539dd466b0ead9af6c9761f7fb160834496e536f16997ac"||
       HashFile(System.IO.Path.Combine(seed,"gate_D1_756.txt"))!="2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156")
      throw new ArgumentException("V7_FROZEN_DIAGNOSTIC_HASH_OR_SCOPE_MISMATCH");
    Console.WriteLine("V7_FROZEN10512_DIAGNOSTIC_NOT_PROSPECTIVE");
   }else if(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!="1"||
       global::SeedSettings.Current?.Base!=40040||global::SeedSettings.Current?.HandoffGate!="D1_756")
     throw new ArgumentException("CP40_REQUIRES_FRESH_PROSPECTIVE_SEED");
  }'''
assert s.count(a)==1,("V7_ANCHOR",s.count(a))
p.write_text(s.replace(a,b))
print("V7_FROZEN_DIAGNOSTIC_SCOPE_APPLIED")

"""CP53 opt-in FAST10 exact source14 compatibility. Original CP40 path unchanged."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/CP34BExecution.cs'
s=p.read_text()
a='  if(FullMode=="STATIC08_FAST10"&&(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!="1"||\n       global::SeedSettings.Current?.Base!=40040||global::SeedSettings.Current?.HandoffGate!="D1_756"))\n    throw new ArgumentException("CP40_REQUIRES_FRESH_PROSPECTIVE_SEED");'
b='''  if(FullMode=="STATIC08_FAST10"){
   if(Environment.GetEnvironmentVariable("RESEARCH_CP53_FAST10_SOURCE14")=="1"){
    string HashFile(string p){using var f=System.IO.File.OpenRead(p);return Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(f)).ToLowerInvariant();}
    string profile=Environment.GetEnvironmentVariable("RESEARCH_CONFIGS")??throw new ArgumentException("CP53_PROFILE_REQUIRED");
    string seed=Environment.GetEnvironmentVariable("SEED_DATA")??throw new ArgumentException("CP53_SEED_REQUIRED");
    if(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!=null||
       global::SeedSettings.Current?.Base!=40049||global::SeedSettings.Current?.HandoffGate!="off"||
       HashFile(profile) is not ("4327c55db5363e18cf2a13ec4aefed905b6ff5b5271d971cf1d657cd0f0271bd" or "ce875397de25d4a2ebd35ec22efcdef562c66ca953d03c41b303a110d90a43cf")||
       HashFile(System.IO.Path.Combine(seed,"base40049_symbol0.bin"))!="ab539d07c2fcf38c41fffbed61850bbed838fdf99b4d3e4c62ddc234fcf19291"||
       HashFile(System.IO.Path.Combine(seed,"base40049_symbol1.bin"))!="7444a1c8736a6194e3eb4d0fb3c40e3889d1f2e5cbe8f65b26afb1ce10fa605b")
      throw new ArgumentException("CP53_SOURCE14_HASH_OR_SCOPE_MISMATCH");
    Console.WriteLine("CP53_FAST10_SOURCE14_EXACT_COMPATIBILITY_PASS");
   }else if(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!="1"||
       global::SeedSettings.Current?.Base!=40040||global::SeedSettings.Current?.HandoffGate!="D1_756")
     throw new ArgumentException("CP40_REQUIRES_FRESH_PROSPECTIVE_SEED");
  }'''
assert s.count(a)==1,("CP53_ANCHOR",s.count(a))
p.write_text(s.replace(a,b))
print("CP53_EXACT_SOURCE14_FAST10_COMPATIBILITY_APPLIED")

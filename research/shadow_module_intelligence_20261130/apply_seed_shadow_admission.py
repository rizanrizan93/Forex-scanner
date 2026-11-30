"""Apply after verified V8, sizing/gate, and reversible overlays.
Shadow input is optional. Existing risk and margin caps, postfill protections, and settlement stay unchanged.
"""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=Path(__file__).resolve().parent
shutil.copyfile(src/'SeedRankTape.cs',root/'native_replay'/'SeedRankTape.cs')
p=root/'native_replay'/'SeedController.cs';s=p.read_text()
def once(a,b):
 global s
 if s.count(a)!=1:raise RuntimeError(f'anchor {s.count(a)}: {a}')
 s=s.replace(a,b,1)
once('readonly HashSet<long> recorded=new();','readonly HashSet<long> recorded=new();readonly SeedRankTape? shadowRanks;')
once('string root=Environment.GetEnvironmentVariable("SEED_DATA")??throw new Exception("SEED_DATA_MISSING");','string root=Environment.GetEnvironmentVariable("SEED_DATA")??throw new Exception("SEED_DATA_MISSING");\n  string? sr=Environment.GetEnvironmentVariable("RESEARCH_SHADOW_RANKS");if(!string.IsNullOrWhiteSpace(sr)){if(c.Modules==null)throw new Exception("SHADOW_REQUIRES_MODULES");shadowRanks=new(sr,c.Base,root);}')
once('foreach(var p in signals){int sl=','foreach(var p in shadowRanks==null?signals:shadowRanks.Select(signals)){int sl=')
once('double units=sym.NormalizeVolumeInUnits','if(shadowRanks!=null)risk*=shadowRanks.Scale(p);\n   double units=sym.NormalizeVolumeInUnits')
once('public object Audit()=>new{Enabled,c,','public object Audit()=>new{ShadowRanks=shadowRanks?.Audit(),Enabled,c,')
p.write_text(s)
print('Optional hash-bound seed shadow admission applied.')

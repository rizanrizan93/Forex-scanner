"""CP08 fresh-tape isolation, default-off research runtime only.
The legacy ../fresh_* path is not keyed by input identity or horizon.
Fresh mode writes evidence into the exact run directory and refuses reuse.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/Replay.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP08_CACHE_ANCHOR',a[:120],s.count(a))
 s=s.replace(a,b)
edit('Path.Combine(Path.GetDirectoryName(args[2])!,"../fresh_xau_tape.json")','TapeCache.CP08Path(args[2],"fresh_xau_tape.json")')
edit('Path.Combine(Path.GetDirectoryName(args[2])!,"../fresh_eur_tape.json")','TapeCache.CP08Path(args[2],"fresh_eur_tape.json")')
edit('class TapeCache{','''class TapeCache{
 public static bool CP08Fresh=>Environment.GetEnvironmentVariable("RESEARCH_V7_CP08_FRESH_TAPES")=="1";
 public static string CP08Path(string output,string name){
  if(name!="fresh_xau_tape.json"&&name!="fresh_eur_tape.json")throw new ArgumentException("CP08_CACHE_NAME");
  return Path.Combine(Path.GetDirectoryName(output)!,CP08Fresh?name:"../"+name);
 }''')
edit('if(File.Exists(path)){var a=JsonSerializer.Deserialize<CacheTape>','if(File.Exists(path)){if(CP08Fresh)throw new InvalidOperationException("CP08_STALE_TAPE_REUSE_FORBIDDEN:"+path);var a=JsonSerializer.Deserialize<CacheTape>')
p.write_text(s)
print("CP08_FRESH_CACHE_ISOLATION_APPLIED_DEFAULT_OFF")

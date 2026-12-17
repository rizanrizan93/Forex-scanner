from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);here=Path(__file__).parent
for name in ("F3mSource15.cs","F3mSource15Qualification.cs"):shutil.copyfile(here/name,root/"native_replay"/name)
p=root/"native_replay/Replay.cs";s=p.read_text()
a='if(args.Length>0&&args[0]=="--f3m-a6-family1")'
assert s.count(a)==1
p.write_text(s.replace(a,'if(args.Length==1&&args[0]=="--f3m-a6c-selftest"){F3mSource15Qualification.SelfTest();return;}\nif(args.Length>0&&args[0]=="--f3m-a6d-integrated"){F3mSource15Qualification.RunIntegrated(args);return;}\nif(args.Length>0&&args[0]=="--f3m-a6c-source15"){F3mSource15Qualification.Run(args);return;}\n'+a))
print("A6C full SOURCE15 candidate installed; no change to legacy donor execution")

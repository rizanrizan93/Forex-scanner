from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);here=Path(__file__).parent
for name in ("F3mA6Replay.cs","F3mFamily1.cs"):shutil.copyfile(here/name,root/"native_replay"/name)
p=root/"native_replay/Replay.cs";s=p.read_text()
a='if(args.Length==1&&args[0]=="--f3m-a5-selftest")'
assert s.count(a)==1
p.write_text(s.replace(a,'if(args.Length>0&&args[0]=="--f3m-a6-family1"){F3mA6Replay.RunFamily1(args);return;}\nif(args.Length>0&&args[0]=="--f3m-a6-seed-parity"){F3mA6Replay.Run(args);return;}\n'+a))
print("A6 historical candidate-to-seed qualification driver installed")

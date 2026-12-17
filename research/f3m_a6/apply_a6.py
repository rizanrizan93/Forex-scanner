from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);here=Path(__file__).parent
shutil.copyfile(here/"F3mA6Replay.cs",root/"native_replay/F3mA6Replay.cs")
p=root/"native_replay/Replay.cs";s=p.read_text()
a='if(args.Length==1&&args[0]=="--f3m-a5-selftest")'
assert s.count(a)==1
p.write_text(s.replace(a,'if(args.Length>0&&args[0]=="--f3m-a6-seed-parity"){F3mA6Replay.Run(args);return;}\n'+a))
print("A6 historical candidate-to-seed qualification driver installed")

#!/usr/bin/env python3
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]);here=Path(__file__).parent
for name in ("F3mSeedTrial.cs","F3mA5Tests.cs"):shutil.copyfile(here/name,root/"native_replay"/name)
p=root/"native_replay/Replay.cs";s=p.read_text()
anchor='if(args.Length==1&&args[0]=="--f3m-a4-selftest")'
assert s.count(anchor)==1
p.write_text(s.replace(anchor,'if(args.Length==1&&args[0]=="--f3m-a5-selftest"){F3mA5Tests.Run();return;}\n'+anchor))
print("A5 paired trial incremental components added, not wired to donor order lifecycle")

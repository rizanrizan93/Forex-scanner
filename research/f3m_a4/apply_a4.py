#!/usr/bin/env python3
"""Add optional incremental D1 input to original CAAE, preserving file-backed behavior."""
from pathlib import Path
import shutil,sys
root=Path(sys.argv[1]);src=Path(__file__).parent
for name in ("F3mCausalInputs.cs","F3mA4Tests.cs"):
    shutil.copyfile(src/name,root/"native_replay"/name)
p=root/"native_replay/CaaeShadowSelector.cs";s=p.read_text()
def edit(a,b):
    global s
    assert s.count(a)==1,(a,s.count(a))
    s=s.replace(a,b)
edit(" readonly DailyGateBar[] bars;", """ readonly IReadOnlyList<DailyGateBar> bars;
 readonly F3mDailyFeed? liveDaily;
 internal CaaeShadowSelector(F3mDailyFeed feed,DateTime start){
  liveDaily=feed??throw new ArgumentNullException(nameof(feed));
  this.start=start;lastApplied=start;bars=feed.Bars;
 }""")
edit("if(bars.Length==0)","if(bars.Count==0)")
edit("i<bars.Length","i<bars.Count")
edit("index<bars.Length","index<bars.Count")
edit("  if(at<lastAt||!double.IsFinite(equity))", """  if(liveDaily!=null&&(at.Kind!=DateTimeKind.Utc||liveDaily.Watermark<at))throw new InvalidOperationException("A4_UNCERTIFIED_DAILY_FEED");
  if(at<lastAt||!double.IsFinite(equity))""")
p.write_text(s)
p=root/"native_replay/Replay.cs";s=p.read_text()
edit('if(args.Length==1&&args[0]=="--f3m-a3-selftest")','if(args.Length==1&&args[0]=="--f3m-a4-selftest"){F3mA4Tests.Run();return;}\nif(args.Length==1&&args[0]=="--f3m-a3-selftest")')
p.write_text(s)
print("A4 incremental D1 input + seed risk component installed; not wired to donor controller or broker")

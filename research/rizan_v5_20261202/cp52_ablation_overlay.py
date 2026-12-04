"""CP52 research-only ablation switches, preserve exact CP51 defaults."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs'
def edit(a,b):
    s=p.read_text()
    assert s.count(a)==1,(a[:150],s.count(a))
    p.write_text(s.replace(a,b))
edit(' readonly CP51Allocator? hyper=', ''' readonly string cp52Mode=Environment.GetEnvironmentVariable("RESEARCH_CP52_MODE")??"BOTH";
 bool CP52Cap=>hyper!=null&&cp52Mode!="MARGIN_ONLY";
 bool CP52Margin=>hyper!=null&&cp52Mode!="CAP_ONLY";
 readonly CP51Allocator? hyper=''')
edit('  if(hyper!=null&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||',
'''  if(cp52Mode!="BOTH"&&(hyper==null||cp52Mode is not ("CAP_ONLY" or "MARGIN_ONLY")))throw new ArgumentException("CP52_INVALID_ABLATION_MODE");
  if(hyper!=null&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||''')
edit('double cap=hyper!=null?hyper.Cap(', 'double cap=CP52Cap?hyper!.Cap(')
edit('cp33DynamicFactor=="CONTROL"&&hyper==null?growthConfig:', 'cp33DynamicFactor=="CONTROL"&&!CP52Cap?growthConfig:')
edit('if(hyper!=null&&v.Account.Equity>=1000)effective=', 'if(CP52Margin&&v.Account.Equity>=1000)effective=')
edit('(hyper!=null&&a.Equity>=1000))){','(CP52Cap&&a.Equity>=1000))){')
edit('growth&&hyper!=null&&a.Equity>=1000?.44:.5','growth&&CP52Margin&&a.Equity>=1000?.44:.5')
edit('HyperEnabled=hyper!=null,HyperAudit=', 'HyperEnabled=hyper!=null,CP52Mode=cp52Mode,HyperAudit=')
print("CP52_ABLATION_OVERLAY_APPLIED")

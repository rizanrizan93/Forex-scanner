"""CP07 reserve proportional loss headroom instead of consuming it in one order.
Research only. Strictly no increase over the existing CP06 clamp; freeze unchanged.
Apply after CP06 shared_headroom and CP07 idle fallback / retention.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP07_SMOOTH_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' long cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected;',''' readonly bool cp07Smooth=Environment.GetEnvironmentVariable("RESEARCH_V7_CP07_SMOOTH_HEADROOM")=="1";
 long cp07SmoothCalls;
 long cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected;''')
edit('  double maximum=available/(cost+1.5*risk);','''  // Maximum 20% of remaining modeled loss capacity per new order.
  // Never widen CP06's headroom. Negative room remains a denial.
  if(cp07Smooth&&available>0){available*=.20;cp07SmoothCalls++;}
  double maximum=available/(cost+1.5*risk);''')
edit('  growthConfig.Validate();','''  growthConfig.Validate();
  if(cp07Smooth&&!cp06SharedHeadroom)throw new ArgumentException("CP07_SMOOTH_REQUIRES_HEADROOM");''')
edit('cp06HeadroomPostRejected,denied,','cp06HeadroomPostRejected,cp07Smooth,cp07SmoothCalls,denied,')
p.write_text(s)
print("CP07_SMOOTH_HEADROOM_APPLIED_DEFAULT_OFF")

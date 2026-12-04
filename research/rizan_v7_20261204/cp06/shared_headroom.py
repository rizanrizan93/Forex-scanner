"""Research-only shared seed/growth headroom budget.
Do not reset the global peak or loosen governor limits. Reserve a 2pp buffer
before the existing 45% freeze. All final V5 checks remain unchanged.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP06_HEADROOM_ANCHOR',a[:130],s.count(a))
 s=s.replace(a,b)
edit(' readonly bool seedSizing;',''' readonly bool seedSizing;
 readonly bool cp06SharedHeadroom=Environment.GetEnvironmentVariable("RESEARCH_V7_CP06_SHARED_HEADROOM")=="1";
 long cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected;
 // Actual mark-to-market loss capacity; keep global peak and all existing risk limits.
 double CP06Clamp(AccountSnapshot a,double desired,double risk,double cost,double step,double min){
  var rs=authority.RiskState;
  if(!double.IsFinite(rs.Peak)||rs.Peak<=0||!double.IsFinite(a.Equity)||a.Equity<=0||!double.IsFinite(risk)||risk<=0||!double.IsFinite(cost)||cost<0||!double.IsFinite(step)||step<=0||!double.IsFinite(min)||min<=0)return 0;
  double available=a.Equity-.57*Math.Max(rs.Peak,a.Equity)-1.5*(a.OpenRisk+a.ReservedRisk);
  double maximum=available/(cost+1.5*risk);
  if(!double.IsFinite(maximum)||maximum<min){cp06HeadroomBlocked++;return 0;}
  if(desired<=maximum)return desired;
  double q=Math.Floor(maximum/step)*step;
  if(q<min){cp06HeadroomBlocked++;return 0;}
  cp06HeadroomReduced++;return Math.Min(desired,q);
 }''')
edit('  growthConfig.Validate();','''  growthConfig.Validate();
  if(cp06SharedHeadroom&&(!Enabled||!GrowthEnabled||!seedSizing||seedCap!=.06||profile!="UNCAPPED40"||Environment.GetEnvironmentVariable("RESEARCH_CP37_FULL")!="STATIC08"||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40"||DiagnosticWallet.Enabled||growthConfig.PositionLimit.HasValue))
    throw new ArgumentException("CP06_SHARED_HEADROOM_SCOPE");''')
edit('  if(q<=0)preflightBlocked++;else if(q<desired-1e-8)preflightReduced++;','''  if(cp06SharedHeadroom&&q>0)q=CP06Clamp(View(now,a,positions,symbols,pending,feeFactor).Account,q,riskUnit,costUnit,step,s.VolumeInUnitsMin);
  if(q<=0)preflightBlocked++;else if(q<desired-1e-8)preflightReduced++;''')
edit('   var proposal=new OrderProposal(id,spec,new CapacityRequest((decimal)volume,riskUnit,','''   double cp06Desired=volume;
   if(cp06SharedHeadroom&&(seed||growth)){
    cp06Desired=CP06Clamp(View(now,a,positions,symbols,pending,feeFactor).Account,volume,(double)riskUnit,costUnit,s.VolumeInUnitsStep,s.VolumeInUnitsMin);
    if(cp06Desired<=0)return Deny("CP06_HEADROOM_MINIMUM");
    if(growth&&cp06Desired<volume-1e-8)return Deny("CP06_HEADROOM_CHANGED");
   }
   var proposal=new OrderProposal(id,spec,new CapacityRequest((decimal)cp06Desired,riskUnit,''')
edit('   if(postCapital<=0||a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5||','''   if(cp06SharedHeadroom&&(seed||growth)&&a.Equity-cost-1.5*(v.Account.OpenRisk+v.Account.ReservedRisk+(double)result.Plan.Risk)<.57*Math.Max(authority.RiskState.Peak,a.Equity)){
    cp06HeadroomPostRejected++;authority.ConfirmRejected(id,false);return Deny("CP06_HEADROOM_POST_COST");
   }
   if(postCapital<=0||a.Margin+(double)result.Plan.IncrementalMargin>postCapital*.5||''')
edit('preflightBlocked,denied,','preflightBlocked,cp06SharedHeadroom,cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected,denied,')
p.write_text(s)
print("CP06_SHARED_HEADROOM_APPLIED_DEFAULT_OFF")

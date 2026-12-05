"""CP13B research-only minimum-volume recovery, no change to hard risk caps."""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs'
s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP13B_ANCHOR',a[:140],s.count(a))
 s=s.replace(a,b)
edit(' long cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected;', ''' readonly bool cp13Recovery=Environment.GetEnvironmentVariable("RESEARCH_V7_CP13_MIN_RECOVERY")=="1";
 long cp13RecoverySizes,cp13RecoveryPostPass;
 long cp06HeadroomReduced,cp06HeadroomBlocked,cp06HeadroomPostRejected;
 // Only one minimum-volume order, when completely flat. Budget 20% of
 // the remaining stressed loss capacity to the unchanged 45% hard freeze.
 bool CP13RecoveryAllowed(AccountSnapshot a,double cost,double risk){
  var rs=authority.RiskState;
  if(!cp13Recovery||rs.Halted||!a.Reconciled||!a.FeedHealthy||!a.AllProtected||
     a.Positions!=0||a.ReservedPositions!=0||a.Margin!=0||a.ReservedMargin!=0||a.OpenRisk!=0||a.ReservedRisk!=0||
     !double.IsFinite(a.Equity)||a.Equity<=0||!double.IsFinite(rs.Peak)||rs.Peak<=0||
     !double.IsFinite(rs.Drawdown)||rs.Drawdown>=.45||!double.IsFinite(cost)||cost<0||!double.IsFinite(risk)||risk<=0)
      return false;
  double room=a.Equity-.55*Math.Max(rs.Peak,a.Equity);
  return room>0&&cost+1.5*risk<=.20*room;
 }
 double CP13RecoverySize(AccountSnapshot a,double desired,double risk,double cost,double step,double min){
  if(desired<min||Math.Abs(min/step-Math.Round(min/step))>1e-8||
     !CP13RecoveryAllowed(a,min*cost,min*risk))return 0;
  cp13RecoverySizes++;return min;
 }''')
edit('if(!double.IsFinite(maximum)||maximum<min){cp06HeadroomBlocked++;return 0;}', '''if(!double.IsFinite(maximum)||maximum<min){
   double recovery=CP13RecoverySize(a,desired,risk,cost,step,min);if(recovery>0)return recovery;
   cp06HeadroomBlocked++;return 0;
  }''')
edit('if(q<min){cp06HeadroomBlocked++;return 0;}', '''if(q<min){
   double recovery=CP13RecoverySize(a,desired,risk,cost,step,min);if(recovery>0)return recovery;
   cp06HeadroomBlocked++;return 0;
  }''')
edit('  growthConfig.Validate();','''  growthConfig.Validate();
  if(cp13Recovery&&(!cp06SharedHeadroom||!cp07Smooth||Environment.GetEnvironmentVariable("RESEARCH_V7_CP07_IDLE_FALLBACK")=="1"))
   throw new ArgumentException("CP13_RECOVERY_SCOPE");''')
edit('    cp06HeadroomPostRejected++;authority.ConfirmRejected(id,false);return Deny("CP06_HEADROOM_POST_COST");','''    if(Math.Abs(volume-s.VolumeInUnitsMin)>1e-8||!CP13RecoveryAllowed(v.Account,cost,(double)result.Plan.Risk)){
     cp06HeadroomPostRejected++;authority.ConfirmRejected(id,false);return Deny("CP06_HEADROOM_POST_COST");
    }
    cp13RecoveryPostPass++;''')
edit('cp07Smooth,cp07SmoothCalls,','cp07Smooth,cp07SmoothCalls,cp13Recovery,cp13RecoverySizes,cp13RecoveryPostPass,')
p.write_text(s)
print("CP13B_MINIMUM_VOLUME_RECOVERY_APPLIED_DEFAULT_OFF")

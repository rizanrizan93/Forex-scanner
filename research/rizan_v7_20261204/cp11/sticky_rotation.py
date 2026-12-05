"""CP11 opt-in sticky allocation. Retain module contracts, authority, and incumbent cap.
Evaluate after 8 newly matured settlements; require two consistent reviews to switch.
No calendar mask, no frequency incentive, no changes to hard risk.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP11_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' long cp07RotationCalls,cp07RotationReduced,cp07RotationInvalid;', ''' long cp07RotationCalls,cp07RotationReduced,cp07RotationInvalid;
 readonly bool cp11Sticky=Environment.GetEnvironmentVariable("RESEARCH_V7_CP11_STICKY")=="1";
 sealed class CP11State {
  public int LastReview,PendingCount;
  public double Current=.08,Pending=.08;
 }
 readonly Dictionary<string,CP11State> cp11States=new();
 long cp11Reviews,cp11Changes;
 double CP11StickyCap(string symbol,DateTime at,List<(DateTime At,double Return)> h,double incumbent){
  int n=h.Count;while(n>0&&h[n-1].At>=at)n--;
  if(!cp11States.TryGetValue(symbol,out var st))cp11States[symbol]=st=new();
  if(n>=24&&(st.LastReview==0||n-st.LastReview>=8)){
   st.LastReview=n;cp11Reviews++;
   var v=h.Skip(Math.Max(0,n-24)).Take(Math.Min(24,n)).Select(x=>x.Return).ToArray();
   double recent=v.TakeLast(8).Average(),longer=v.Average();
   double desired=recent<0?(longer<0?.04:.06):.08;
   if(desired==st.Current){st.PendingCount=0;st.Pending=desired;}
   else{
    if(st.Pending==desired)st.PendingCount++;else{st.Pending=desired;st.PendingCount=1;}
    if(st.PendingCount>=2){st.Current=desired;st.PendingCount=0;cp11Changes++;}
   }
  }
  if(st.Current<incumbent)cp07RotationReduced++;
  return Math.Min(incumbent,st.Current);
 }''')
edit('  var v=h.Where(x=>x.At<at).TakeLast(24).Select(x=>x.Return).ToArray();','  if(cp11Sticky)return CP11StickyCap(symbol,at,h,incumbent);\n  var v=h.Where(x=>x.At<at).TakeLast(24).Select(x=>x.Return).ToArray();')
edit('  growthConfig.Validate();','  growthConfig.Validate();\n  if(cp11Sticky&&!cp07Rotation)throw new ArgumentException("CP11_STICKY_REQUIRES_ROTATION");')
edit('cp07RotationInvalid,CP07RotationSettlements=','cp07RotationInvalid,cp11Sticky,cp11Reviews,cp11Changes,CP07RotationSettlements=')
p.write_text(s)
print("CP11_STICKY_ROTATION_APPLIED_DEFAULT_OFF")

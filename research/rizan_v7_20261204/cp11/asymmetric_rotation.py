"""CP11B asymmetric persistence: preserve strategy contracts; reduce exposure promptly,
restore only after two distinct matured reviews. No cap above the original CP07
on the same settlement path. Research opt-in, no live changes.
"""
from pathlib import Path
import sys
p=Path(sys.argv[1])/'native_replay/V5ReplayGate.cs';s=p.read_text()
def edit(a,b):
 global s
 assert s.count(a)==1,('CP11B_ANCHOR',a,s.count(a))
 s=s.replace(a,b)
edit(' readonly bool cp11Sticky=Environment.GetEnvironmentVariable("RESEARCH_V7_CP11_STICKY")=="1";',''' readonly bool cp11Sticky=Environment.GetEnvironmentVariable("RESEARCH_V7_CP11_STICKY")=="1";
 readonly bool cp11Asym=Environment.GetEnvironmentVariable("RESEARCH_V7_CP11_ASYMMETRIC")=="1";''')
edit('  if(n>=24&&(st.LastReview==0||n-st.LastReview>=8)){','''  if(cp11Asym){
   if(n>=16&&n!=st.LastReview){
    if(n<st.LastReview)throw new Exception("CP11B_NONMONOTONIC");
    st.LastReview=n;cp11Reviews++;
    var recentValues=h.Skip(Math.Max(0,n-24)).Take(Math.Min(24,n)).Select(x=>x.Return).ToArray();
    double recentMean=recentValues.TakeLast(8).Average(),longerMean=recentValues.Average();
    double proposed=recentMean<0?(longerMean<0?.04:.06):.08;
    if(proposed<st.Current){st.Current=proposed;st.Pending=proposed;st.PendingCount=0;cp11Changes++;}
    else if(proposed>st.Current){
     if(st.Pending==proposed)st.PendingCount++;else{st.Pending=proposed;st.PendingCount=1;}
     if(st.PendingCount>=2){st.Current=proposed;st.PendingCount=0;cp11Changes++;}
    }else{st.Pending=proposed;st.PendingCount=0;}
   }
   if(st.Current<incumbent)cp07RotationReduced++;
   return Math.Min(incumbent,st.Current);
  }
  if(n>=24&&(st.LastReview==0||n-st.LastReview>=8)){''')
edit('  if(cp11Sticky&&!cp07Rotation)','  if(cp11Asym&&!cp11Sticky)throw new ArgumentException("CP11B_REQUIRES_STICKY");\n  if(cp11Sticky&&!cp07Rotation)')
edit('cp11Sticky,cp11Reviews,cp11Changes,','cp11Sticky,cp11Asym,cp11Reviews,cp11Changes,')
p.write_text(s)
print("CP11B_ASYMMETRIC_APPLIED_DEFAULT_OFF")

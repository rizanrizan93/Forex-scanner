using System.Globalization;
sealed class CP201PortfolioSelector {
  record Mark(DateTime At,double N,double S);
  record Score(string Donor,string Cohort,double N,double S,double RN,double RS,double DD,double Distance,DateTime Known);
  readonly Dictionary<(string Donor,string Cohort),Mark[]> paths=new();
  readonly List<object> switches=new();
  DateTime lastDay,lastSwitch;
  int evaluations,unknown,heldMissing,heldNoEdge; readonly bool persistent=Environment.GetEnvironmentVariable("RESEARCH_CP202_PERSIST") == "1";
  readonly bool fresh=Environment.GetEnvironmentVariable("RESEARCH_CP203_FRESH")=="1";
  int freshEvaluations,freshUnavailable,walletMatched,walletMissing; readonly bool matched=Environment.GetEnvironmentVariable("RESEARCH_CP205_MATCHED") == "1";
  readonly bool protectedRecovery=Environment.GetEnvironmentVariable("RESEARCH_CP205_RECOVERY")=="1";
  bool recovery;int recoveryActivations,recoveryExits;
  public bool Enabled{get;}
  public string Mode{get;private set;}="I";
  public CP201PortfolioSelector(){
    Enabled=Environment.GetEnvironmentVariable("RESEARCH_CP201_PORTFOLIO")=="1";
    if(!Enabled)return;
    var file=Environment.GetEnvironmentVariable("CP201_SHADOW_FILE")??throw new Exception("CP201_SHADOW_REQUIRED");
    var rows=File.ReadLines(file).Skip(1).Select(l=>{
      var v=l.Split(',');if(v.Length!=5||v[1] is not ("I" or "X" or "M"))throw new Exception("CP201_SHADOW_SCHEMA");
      var t=DateTimeOffset.Parse(v[0],CultureInfo.InvariantCulture).UtcDateTime;
      double n=double.Parse(v[3],CultureInfo.InvariantCulture),s=double.Parse(v[4],CultureInfo.InvariantCulture);
      if(!double.IsFinite(n)||!double.IsFinite(s)||n<=0||s<=0)throw new Exception("CP201_SHADOW_EQUITY");
      return (Donor:v[1],Cohort:v[2],Mark:new Mark(t,n,s));
    }).GroupBy(r=>(r.Donor,r.Cohort));
    foreach(var g in rows){
      var a=g.Select(r=>r.Mark).OrderBy(m=>m.At).ToArray();
      if(a.Select(m=>m.At).Distinct().Count()!=a.Length)throw new Exception("CP201_SHADOW_DUP");
      paths.Add(g.Key,a);
    }
    if(paths.Count==0)throw new Exception("CP201_SHADOW_EMPTY");
    if(fresh&&(!paths.Keys.Any(k=>k.Cohort=="FRESH"&&k.Donor=="I")||!paths.Keys.Any(k=>k.Cohort=="FRESH"&&k.Donor=="X")||!paths.Keys.Any(k=>k.Cohort=="FRESH"&&k.Donor=="M")))throw new Exception("CP203_THREE_FRESH_COHORTS_REQUIRED");
  }
  static int Prior(Mark[] a,DateTime at){
    int lo=0,hi=a.Length;while(lo<hi){int m=(lo+hi)/2;if(a[m].At<at)lo=m+1;else hi=m;}return lo-1;
  }
  static Score? Evaluate(string donor,string cohort,Mark[] a,DateTime at,double wallet){
    if(!double.IsFinite(wallet)||wallet<=0)return null;
    int e=Prior(a,at);if(e<0||a[e].At<at.AddDays(-7))return null;
    int b=Prior(a,a[e].At.AddDays(-89));if(b<0||a[b].At<a[e].At.AddDays(-97)||e-b<60)return null;
    var z=a[e];var x=a[b];
    if(z.N<wallet*.25||z.N>wallet*4||z.S<wallet*.25||z.S>wallet*4)return null;
    double rn=Math.Log(z.N/x.N),rs=Math.Log(z.S/x.S);
    double pn=x.N,ps=x.S,dn=0,ds=0;
    for(int i=b+1;i<=e;i++){pn=Math.Max(pn,a[i].N);ps=Math.Max(ps,a[i].S);dn=Math.Max(dn,1-a[i].N/pn);ds=Math.Max(ds,1-a[i].S/ps);}
    return new Score(donor,cohort,rn-.5*dn,rs-.5*ds,rn,rs,Math.Max(dn,ds),Math.Max(Math.Abs(Math.Log(z.N/wallet)),Math.Abs(Math.Log(z.S/wallet))),z.At);
  }
  static string Choose(Score? incumbent,Score[] alternatives){
    if(incumbent==null)return "I";
    return alternatives.Where(s=>s.RN>0&&s.RS>0&&s.DD<.50&&s.N>incumbent.N+.05&&s.S>incumbent.S+.05)
      .OrderByDescending(s=>Math.Min(s.N,s.S)).ThenBy(s=>s.Donor,StringComparer.Ordinal).Select(s=>s.Donor).FirstOrDefault()??"I";
  }
  // Common timestamps across the three continuously running native shadows.
  // Comparability is explicit: fresh same-start portfolios may grow apart.
  // The wallet ratio is reported; do not use scaled synthetic P&L as fills.
  static Score[] FreshScores(Dictionary<(string Donor,string Cohort),Mark[]> p,DateTime at,double wallet,string cohort="FRESH"){
    if(!double.IsFinite(wallet)||wallet<=0)return Array.Empty<Score>();
    var donors=new[]{"I","X","M"};
    var maps=donors.Select(d=>p[(d,cohort)].Where(m=>m.At<at&&m.At>=at.AddDays(-100)).ToDictionary(m=>m.At)).ToArray();
    var common=maps[0].Keys.Where(t=>maps[1].ContainsKey(t)&&maps[2].ContainsKey(t)).OrderBy(t=>t).ToArray();
    if(common.Length<22||common[^1]<at.AddDays(-7))return Array.Empty<Score>();
    int e=common.Length-1,b=Array.FindLastIndex(common,t=>t<=common[e].AddDays(-28));
    if(b<0||common[b]<common[e].AddDays(-35)||e-b<20)return Array.Empty<Score>();
    int slow=Array.FindLastIndex(common,t=>t<=common[e].AddDays(-89));
    if(slow<0||common[slow]<common[e].AddDays(-97)||e-slow<60)slow=b;
    var result=new List<Score>();
    for(int d=0;d<3;d++){
      var a=maps[d];var z=a[common[e]];var x=a[common[b]];var w=a[common[slow]];
      double rn=Math.Log(z.N/x.N),rs=Math.Log(z.S/x.S);
      double pn=w.N,ps=w.S,dn=0,ds=0;
      for(int i=slow+1;i<=e;i++){var m=a[common[i]];pn=Math.Max(pn,m.N);ps=Math.Max(ps,m.S);dn=Math.Max(dn,1-m.N/pn);ds=Math.Max(ds,1-m.S/ps);}
      double n=rn*.6+Math.Log(z.N/w.N)*28/Math.Max(28,(z.At-w.At).TotalDays)*.4-.5*dn;
      double s=rs*.6+Math.Log(z.S/w.S)*28/Math.Max(28,(z.At-w.At).TotalDays)*.4-.5*ds;
      result.Add(new Score(donors[d],cohort,n,s,rn,rs,Math.Max(dn,ds),Math.Max(Math.Abs(Math.Log(z.N/wallet)),Math.Abs(Math.Log(z.S/wallet))),z.At));
    }
    return result.ToArray();
  }
  static Score[] WalletScores(Dictionary<(string Donor,string Cohort),Mark[]> p,DateTime at,double wallet){
    if(!double.IsFinite(wallet)||wallet<=0)return Array.Empty<Score>();
    var donors=new[]{"I","X","M"};
    // Only complete native three-donor cohorts, all observation dates
    // common within a cohort; no future timestamps or terminal balances.
    var all=p.Keys.Select(k=>k.Cohort).Distinct().Where(c=>donors.All(d=>p.ContainsKey((d,c))))
      .SelectMany(c=>FreshScores(p,at,wallet,c)).Where(s=>s.Distance<=Math.Log(4.0)).ToArray();
    // Prefer a comparable same-start path; otherwise use closest
    // wallet. All scores use the same 28/90-day scale.
    return all.GroupBy(s=>s.Donor).Select(g=>g.OrderBy(s=>s.Cohort=="FRESH"?0:1)
       .ThenBy(s=>s.Distance).ThenByDescending(s=>s.Known).ThenBy(s=>s.Cohort,StringComparer.Ordinal).First()).ToArray();
  }
  static string ChooseMatched(string current,Score[] all){
    var active=all.FirstOrDefault(s=>s.Donor==current);
    if(active==null)return current;
    return all.Where(s=>s.Donor!=current&&s.RN>0&&s.RS>0&&s.N>0&&s.S>0&&s.DD<.50&&s.N>active.N+.025&&s.S>active.S+.025)
      .OrderByDescending(s=>Math.Min(s.N,s.S)).ThenBy(s=>s.Distance).ThenBy(s=>s.Donor,StringComparer.Ordinal).Select(s=>s.Donor).FirstOrDefault()??current;
  }
  static string ChooseFresh(string current,Score[] all){
    var active=all.FirstOrDefault(s=>s.Donor==current);
    if(active==null)return current;
    return all.Where(s=>s.Donor!=current&&s.RN>0&&s.RS>0&&s.DD<.50&&s.N>active.N+.025&&s.S>active.S+.025)
       .OrderByDescending(s=>Math.Min(s.N,s.S)).ThenBy(s=>s.Donor,StringComparer.Ordinal).Select(s=>s.Donor).FirstOrDefault()??current;
  }
  static string ChoosePersistent(string current,Score? active,Score[] alternatives){
    if(active==null)return current;
    return alternatives.Where(s=>s.Donor!=current&&s.RN>0&&s.RS>0&&s.DD<.50&&s.N>active.N+.05&&s.S>active.S+.05)
      .OrderByDescending(s=>Math.Min(s.N,s.S)).ThenBy(s=>s.Donor,StringComparer.Ordinal).Select(s=>s.Donor).FirstOrDefault()??current;
  }
  public void Advance(DateTime at,double wallet,bool idle){
    if(!Enabled||!idle||at.Date==lastDay)return;
    lastDay=at.Date;evaluations++;
    var best=paths.Where(k=>!protectedRecovery||!k.Key.Cohort.StartsWith("NATIVE_",StringComparison.Ordinal)).Select(k=>Evaluate(k.Key.Donor,k.Key.Cohort,k.Value,at.Date,wallet)).OfType<Score>()
      .GroupBy(s=>s.Donor).Select(g=>g.OrderBy(s=>s.Distance).ThenByDescending(s=>s.Known).ThenBy(s=>s.Cohort,StringComparer.Ordinal).First()).ToArray();
    if(fresh){
      var scores=FreshScores(paths,at.Date,wallet);
      if(scores.Length==3){best=scores;freshEvaluations++;}
      else {freshUnavailable++;best=best.Where(s=>s.Cohort!="FRESH").ToArray();}
    }
    bool coldMatched=matched&&fresh&&wallet<1000;
    var incumbent=best.FirstOrDefault(s=>s.Donor=="I");
    var active=best.FirstOrDefault(s=>s.Donor==Mode);
    string baselineWant=fresh&&best.Length==3&&best.All(s=>s.Cohort=="FRESH")?ChooseFresh(Mode,best):persistent||fresh?ChoosePersistent(Mode,active,best):Choose(incumbent,best.Where(s=>s.Donor!="I").ToArray());
    string want=baselineWant;
    if(protectedRecovery&&recovery&&wallet>=1000){recovery=false;recoveryExits++;}
    if(coldMatched&&(!protectedRecovery||recovery||wallet<=100)){
      var comparable=WalletScores(paths,at.Date,wallet);
      bool sufficient=comparable.Any(s=>s.Donor==Mode)&&comparable.Length>=2;
      if(sufficient)walletMatched++;else walletMissing++;
      string alternative=ChooseMatched(Mode,comparable);
      bool canActivate=sufficient&&alternative!=baselineWant&&
        (alternative==Mode||lastSwitch==default||at>=lastSwitch.AddDays(14));
      if(!protectedRecovery||recovery||canActivate){
        if(protectedRecovery&&!recovery){recovery=true;recoveryActivations++;}
        best=comparable;active=best.FirstOrDefault(s=>s.Donor==Mode);want=alternative;
      }
    }
    if(incumbent==null)unknown++;
    if(persistent&&want==Mode){if(active==null)heldMissing++;else heldNoEdge++;}
    if(want==Mode||lastSwitch!=default&&at<lastSwitch.AddDays(14))return;
    switches.Add(new{At=at,From=Mode,To=want,Wallet=wallet,Evidence=best});Mode=want;lastSwitch=at;
  }
  public object Audit()=>new{Enabled,Mode,Cohorts=paths.Count,Evaluations=evaluations,Unknown=unknown,Persistent=persistent,Fresh=fresh,FreshEvaluations=freshEvaluations,FreshUnavailable=freshUnavailable,WalletMatchedEnabled=matched,ProtectedRecovery=protectedRecovery,RecoveryActive=recovery,RecoveryActivations=recoveryActivations,RecoveryExits=recoveryExits,WalletMatched=walletMatched,WalletMissing=walletMissing,HeldMissing=heldMissing,HeldNoEdge=heldNoEdge,Switches=switches,Policy="paired native archived daily equity; 90d trailing log growth minus drawdown; nearest comparable cohort; strict prior time; flat switch 14d dwell; M5 surrogate"};
  public static void SelfTest(){
    var t=DateTime.UnixEpoch.AddDays(12000);
    var a=Enumerable.Range(0,101).Select(i=>new Mark(t.AddDays(i-100),100*Math.Exp(i*.003),100*Math.Exp(i*.002))).ToArray();
    var b=Evaluate("X","A",a,t,100)!;
    var altered=a.Select(m=>m.At>=t?m with{N=1e99,S=1e99}:m).ToArray();
    var c=Evaluate("X","A",altered,t,100);
    if(b==null||b!=c||Evaluate("X","A",a,t,10000)!=null||Evaluate("X","A",a.TakeLast(20).ToArray(),t,100)!=null||Choose(null,new[]{b})!="I")throw new Exception("CP201_PORTFOLIO_CAUSAL");
    var i=b with{Donor="I",N=-.1,S=-.1};
    if(Choose(i,new[]{b})!="X"||Choose(i,new[]{b with{RS=-.1}})!="I"||Choose(i,new[]{b with{DD=.6}})!="I")throw new Exception("CP201_PORTFOLIO_CHOOSE");
    if(ChoosePersistent("X",null,new[]{i})!="X"||
     ChoosePersistent("X",b,new[]{i})!="X"||
     ChoosePersistent("X",b,new[]{i with{N=b.N+.10,S=b.S+.10,RN=.10,RS=.10}})!="I"||
     ChoosePersistent("I",i,new[]{b})!="X"||
     ChoosePersistent("M",null,Array.Empty<Score>())!="M")throw new Exception("CP202_PERSISTENCE");
    var fd=new Dictionary<(string Donor,string Cohort),Mark[]>();
    fd[("I","FRESH")]=a.Select(m=>m with{N=100,S=100}).ToArray();
    fd[("X","FRESH")]=a;
    fd[("M","FRESH")]=a.Select(m=>m with{N=100,S=100}).ToArray();
    var f1=FreshScores(fd,t,100);
    if(f1.Length!=3||ChooseFresh("I",f1)!="X"||ChooseFresh("X",Array.Empty<Score>())!="X")throw new Exception("CP203_FRESH_COMPETITION");
    fd[("X","FRESH")]=altered;
    if(!f1.SequenceEqual(FreshScores(fd,t,100)))throw new Exception("CP203_FUTURE_PERTURBATION");
    fd[("M","FRESH")]=a.TakeLast(10).ToArray();
    if(FreshScores(fd,t,100).Length!=0)throw new Exception("CP203_SPARSE_COMMON_MARKS");
    fd[("M","FRESH")]=a.Select(m=>m with{N=100,S=100}).ToArray();
    fd[("X","FRESH")]=a.Select(m=>m with{N=m.N*100,S=m.S*100}).ToArray();
    fd[("I","OTHER")]=fd[("I","FRESH")];fd[("M","OTHER")]=fd[("M","FRESH")];fd[("X","OTHER")]=a;
    var ws=WalletScores(fd,t,100);
    if(ws.Length!=3||ws.First(s=>s.Donor=="X").Cohort!="OTHER"||ChooseMatched("I",ws)!="X"||
       ChooseMatched("I",ws.Where(s=>s.Donor!="I").ToArray())!="I"||
       ChooseMatched("I",ws.Select(s=>s.Donor=="X"?s with{S=-.01}:s).ToArray())!="I")throw new Exception("CP205_MATCHED_COHORT");
    Console.WriteLine("CP205B PASS wallet comparable paired cohort, positive edge, missing evidence fallback");
    Console.WriteLine("CP203A PASS common native shadow timestamps, paired relative edge, future perturbation, sparse fallback");
    Console.WriteLine("CP202A PASS keep current on missing evidence, require paired relative improvement, reversible donor competition");
    Console.WriteLine("CP201B PASS future perturbation, sparse/wallet fallback, paired relative growth and risk");
  }
}

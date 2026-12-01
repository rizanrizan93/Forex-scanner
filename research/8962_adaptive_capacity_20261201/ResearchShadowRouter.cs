using System.Text.Json;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;

// Research raw-price router. Incumbent strategy admission and sizing are unchanged.
// Completed M1 shadow outcomes become eligible strictly after their close timestamp.
// No production cBot deployment or guarantee of future edge.
static class ResearchShadowRouter {
    internal sealed record Candidate(DateTime At,string Origin,int Side,double Atr,double Sl,double Tp,int Hold);
    sealed record Outcome(DateTime Closed,double R,int Regime);
    sealed record Day(DateTime At,double High,double Low,double Close);
    sealed record Decision(DateTime At,string Origin,int Regime,int Matured,double Score,bool Eligible,bool Selected,string Reason);
    public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_SHADOW_ROUTER")=="1";
    static List<(DateTime At,int Regime)> Regimes(Data data){
        var days=new List<Day>();
        foreach(var r in data.Rows){
            var d=r.At.Date;
            if(days.Count==0||days[^1].At!=d)days.Add(new(d,r.High,r.Low,r.Close));
            else{var x=days[^1];days[^1]=new(d,Math.Max(x.High,r.High),Math.Min(x.Low,r.Low),r.Close);}
        }
        var result=new List<(DateTime,int)>();var vol=new List<double>();double f=0,s=0,atr=0;
        for(int i=0;i<days.Count;i++){
            var d=days[i];double prev=i==0?d.Close:days[i-1].Close;
            double tr=Math.Max(d.High-d.Low,Math.Max(Math.Abs(d.High-prev),Math.Abs(d.Low-prev)));
            atr=i==0?tr:atr+(tr-atr)*2/15;f=i==0?d.Close:f+(d.Close-f)*2/21;s=i==0?d.Close:s+(d.Close-s)*2/81;
            double v=atr/d.Close;var past=vol.Skip(Math.Max(0,vol.Count-120)).OrderBy(z=>z).ToArray();
            bool stress=past.Length>=60&&v>past[(int)Math.Floor(.85*(past.Length-1))];vol.Add(v);
            int regime=i<79?0:stress?3:f-s>.5*atr?1:s-f>.5*atr?-1:0;
            result.Add((d.At.AddDays(1),regime));
        }
        return result;
    }
    static Outcome? Shadow(Data data,Candidate x,int regime,bool btc){
        int i=data.Lower(x.At);
        if(i>=data.Rows.Length||data.Rows[i].At!=x.At||!double.IsFinite(x.Atr)||x.Atr<=0)return null;
        var first=data.Rows[i];double p=first.Open,d=x.Sl*x.Atr,fee=btc?.003*p:2*(Math.Max(first.Spread,.01)+.10);
        if(d<2*fee)return null;double last=0;
        for(int j=i;j<data.Rows.Length;j++){
            var r=data.Rows[j];double v=x.Side*(r.Open-p);double? ret=null;
            if(btc&&(r.At.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||r.At.DayOfWeek==DayOfWeek.Friday&&r.At.Hour>=22))ret=last;
            else if(v<=-d)ret=v;
            else if(v>=d*x.Tp)ret=d*x.Tp;
            else if(r.At-x.At>=TimeSpan.FromMinutes(x.Hold))ret=v;
            else if(btc&&j>i&&r.At-data.Rows[j-1].At>TimeSpan.FromMinutes(1))ret=v;
            else {
                double bad=x.Side*((x.Side==1?r.Low:r.High)-p),good=x.Side*((x.Side==1?r.High:r.Low)-p);
                if(bad<=-d)ret=-d;else if(good>=d*x.Tp)ret=d*x.Tp;
            }
            if(ret.HasValue){
                double financing=btc?0:p*.00030*(r.At.Date-x.At.Date).TotalDays;
                return new(r.At.AddMinutes(1),(ret.Value-fee-financing)/(d+fee),regime);
            }
            last=x.Side*(r.Close-p);
        }
        return null; // Censored tail never becomes a training observation.
    }
    public static List<Candidate> Select(Data data,List<Candidate> candidates,bool btc){
        if(!Enabled)return candidates;
        var regimes=Regimes(data);int j=-1;var histories=new Dictionary<string,List<Outcome>>();var decisions=new List<Decision>();var result=new List<Candidate>();
        foreach(var group in candidates.OrderBy(x=>x.At).ThenBy(x=>x.Origin,StringComparer.Ordinal).GroupBy(x=>x.At)){
            var at=group.Key;while(j+1<regimes.Count&&regimes[j+1].At<=at)j++;
            int rg=j>=0?regimes[j].Regime:0;
            var scored=new List<(Candidate C,int N,double Score,bool Eligible,string Reason)>();
            foreach(var c in group){
                if(!histories.TryGetValue(c.Origin,out var hist))histories[c.Origin]=hist=new();
                var v=hist.Where(y=>y.Closed<at).OrderBy(y=>y.Closed).TakeLast(16).ToArray();
                int n=v.Length;double score=0;bool eligible=false;string reason;
                int i=data.Lower(at);bool valid=i<data.Rows.Length&&data.Rows[i].At==at&&double.IsFinite(c.Atr)&&c.Atr>0;
                if(!valid)reason="MISSING_ENTRY_BAR";
                else if(rg==3)reason="VOLATILITY_STRESS";
                else if(n<5){eligible=true;reason="LOW_RISK_PROBATION";}
                else{
                    double cnt=n,sum=0,sq=0;foreach(var y in v){double w=y.Regime==rg?1.5:1;cnt+=w-1;sum+=w*y.R;sq+=w*y.R*y.R;}
                    double sd=Math.Sqrt(Math.Max(0,sq/cnt-Math.Pow(sum/cnt,2)));
                    score=sum/(cnt+4)-.5*sd/Math.Sqrt(cnt);
                    eligible=score>.025;reason=eligible?"POSITIVE_SHADOW_EDGE":"EDGE_BELOW_THRESHOLD";
                }
                scored.Add((c,n,score,eligible,reason));
                // Even denied and nonselected candidates are tracked in shadow, so a module
                // can regain eligibility after new completed positive observations.
                var outcome=Shadow(data,c,rg,btc);if(outcome!=null)hist.Add(outcome);
            }
            var winner=scored.Where(x=>x.Eligible).OrderByDescending(x=>x.Score).ThenBy(x=>x.C.Origin,StringComparer.Ordinal).FirstOrDefault();
            if(winner.C!=null)result.Add(winner.C);
            foreach(var x in scored)decisions.Add(new(at,x.C.Origin,rg,x.N,x.Score,x.Eligible,winner.C==x.C,x.Reason));
        }
        string? folder=Environment.GetEnvironmentVariable("RESEARCH_ROUTER_AUDIT_DIR");
        if(!string.IsNullOrWhiteSpace(folder)){Directory.CreateDirectory(folder);File.WriteAllText(Path.Combine(folder,btc?"btc_router.json":"xau_router.json"),JsonSerializer.Serialize(decisions));}
        Console.WriteLine((btc?"BTC":"XAU")+"_CAUSAL_SHADOW_ROUTER candidates="+candidates.Count+" selected="+result.Count);
        return result;
    }
}

using System.Text.Json;
using Rizan.Portfolio;
using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

// Opt-in research driver. Never mutates frozen files or an open basket.
// Raw single-position paired shadows, not full independent native basket execution.
// The forward iterator consumes only rows strictly before the next decision.
static class IncumbentContractRouter {
    public static bool Enabled=>Environment.GetEnvironmentVariable("RESEARCH_CONTRACT_ROUTER")=="1";
    sealed record Parameters(double Stop,double Target);
    sealed record Idea(DateTime At,int Side,double Scale,double Anchor);
    sealed record Day(DateTime At,double High,double Low,double Close);
    sealed record Evidence(DateTime Entry,DateTime Closed,int Regime,double[] Delta);
    sealed record Score(int Alternative,int Days,int SameRegime,double Normal,double Stress,bool Eligible);
    sealed record Choice(DateTime At,string Symbol,int Regime,int Pick,double Stop,double Target,Score[] Scores);
    sealed record Applied(DateTime At,string Symbol,int Pick,double Stop,double Target,bool Incumbent);
    static readonly Dictionary<(string,DateTime),Choice> choices=new();
    static readonly List<Applied> applied=new();
    static ResearchCase? original;
    static string? folder;
    static List<(DateTime Available,int Regime)> Regimes(Data d){
        var days=new List<Day>();
        foreach(var r in d.Rows){
            var t=r.At.Date;
            if(days.Count==0||days[^1].At!=t)days.Add(new(t,r.High,r.Low,r.Close));
            else {var x=days[^1];days[^1]=new(t,Math.Max(x.High,r.High),Math.Min(x.Low,r.Low),r.Close);}
        }
        var result=new List<(DateTime,int)>();var vols=new List<double>();double f=0,s=0,atr=0;
        for(int i=0;i<days.Count;i++){
            var x=days[i];double p=i==0?x.Close:days[i-1].Close,tr=Math.Max(x.High-x.Low,Math.Max(Math.Abs(x.High-p),Math.Abs(x.Low-p)));
            f=i==0?x.Close:f+(x.Close-f)*2/21;s=i==0?x.Close:s+(x.Close-s)*2/81;
            atr=i==0?tr:atr+(tr-atr)*2/15;double v=atr/x.Close;
            var past=vols.TakeLast(120).OrderBy(q=>q).ToArray();
            bool stress=past.Length>=60&&v>past[(int)Math.Floor(.85*(past.Length-1))];vols.Add(v);
            int g=i<79?0:stress?3:f-s>.5*atr?1:s-f>.5*atr?-1:0;
            result.Add((x.At.AddDays(1),g));
        }
        return result;
    }
    sealed class Shadow {
        public readonly int Side;public readonly double Entry,Distance,Target,Cost,Slip,BE;public readonly DateTime Deadline;
        public double Stop;public double? R;public DateTime Closed;
        public Shadow(Idea i,Parameters p,Row r,bool xau,int stress,double be){
            Side=i.Side;double spread=Math.Max(0,r.Spread),fee=(xau?.12:.00006)*stress;
            Slip=(xau?.10:.00001)*stress;Cost=fee;Entry=r.Open+(Side>0?spread*stress:0)+Side*Slip;
            Distance=xau?Math.Max(.5,Math.Max(p.Stop*i.Scale,Side*(Entry-i.Anchor))):p.Stop*i.Scale;
            if(!double.IsFinite(Distance)||Distance<=0)throw new Exception("INVALID_SHADOW_DISTANCE");
            Stop=Entry-Side*Distance;Target=Entry+Side*Distance*p.Target;BE=xau?double.PositiveInfinity:be;
            var deadline=i.At.AddMinutes(xau?480:240);var daily=i.At.Date.AddHours(20).AddMinutes(xau?-1:0);
            Deadline=deadline<daily?deadline:daily;
        }
        void Close(Row r,double quote){
            R=(Side*(quote-Entry)-Slip-Cost)/(Distance+Cost+Slip);Closed=r.At.AddMinutes(1);
        }
        public void Step(Row r,int stress){
            if(R.HasValue)return;
            double shift=Side<0?Math.Max(0,r.Spread)*stress:0;
            double o=r.Open+shift,lo=r.Low+shift,hi=r.High+shift;
            if(Side*(o-Stop)<=0){Close(r,o);return;}
            if(Side*(o-Target)>=0){Close(r,Target);return;}
            if(r.At>=Deadline){Close(r,o);return;}
            double adverse=Side==1?lo:hi,favorable=Side==1?hi:lo;
            if(Side*(adverse-Stop)<=0){Close(r,Stop);return;}
            if(Side*(favorable-Target)>=0){Close(r,Target);return;}
            // Conservative EUR break-even approximation, effective on next bar only.
            if(Side*(favorable-Entry)>=BE*Distance)Stop=Side>0?Math.Max(Stop,Entry):Math.Min(Stop,Entry);
        }
    }
    sealed class Pair {
        public readonly Idea Signal;public readonly int Regime;public readonly Shadow[] Legs;
        public Pair(Idea i,Parameters[] p,Row r,bool xau,int regime,double be){
            Signal=i;Regime=regime;Legs=new Shadow[p.Length*2];
            for(int k=0;k<p.Length;k++)for(int c=1;c<=2;c++)Legs[k*2+c-1]=new(i,p[k],r,xau,c,be);
        }
        public Evidence? Step(Row r){
            for(int k=0;k<Legs.Length;k++)Legs[k].Step(r,k%2+1);
            if(Legs.Any(q=>!q.R.HasValue))return null;
            var a=new double[Legs.Length];for(int k=2;k<a.Length;k++)a[k]=Legs[k].R!.Value-Legs[k%2].R!.Value;
            return new(Signal.At,Legs.Max(q=>q.Closed),Regime,a);
        }
    }
    static (double Lower,int Same) Lower(Evidence[] hist,int ix,int regime){
        // One average per entry day prevents many overlapping signals dominating sample count.
        var daily=hist.GroupBy(x=>x.Entry.Date).Select(g=>new{Day=g.Key,Mean=g.Average(z=>z.Delta[ix]),Regime=g.First().Regime})
            .OrderBy(z=>z.Day).TakeLast(48).ToArray();
        double n=0,sum=0,sq=0;int same=0;
        foreach(var q in daily){double w=q.Regime==regime?1.5:1;if(q.Regime==regime)same++;n+=w;sum+=w*q.Mean;sq+=w*q.Mean*q.Mean;}
        if(n<=0)return (0,same);double m=sum/n,sd=Math.Sqrt(Math.Max(0,sq/n-m*m));
        return (sum/(n+4)-.75*sd/Math.Sqrt(daily.Length),same);
    }
    static void BuildOne(Data d,Tape tape,bool xau,Parameters[] configs,double be){
        string symbol=xau?"XAUUSD":"EURUSD";
        var ideas=tape.Signals.OrderBy(q=>q.Key).Select(q=>{
            if(xau){var x=(X.Signal)q.Value.Signal;return x.Origin==EntryFamilies.Incumbent&&ResearchXau.IsOriginal(q.Key)?new Idea(q.Key,x.Side,x.Atr,x.Anchor):null;}
            var e=(E.Signal)q.Value.Signal;return new Idea(q.Key,e.Side,e.Distance,e.Anchor);
        }).Where(q=>q!=null).Select(q=>q!).Where(q=>double.IsFinite(q.Scale)&&q.Scale>0&&q.At<=d.Rows[^1].At).ToArray();
        var rg=Regimes(d);int j=-1,cursor=0;var active=new List<Pair>();var completed=new List<Evidence>();
        foreach(var i in ideas){
            int row=d.Lower(i.At);if(row>=d.Rows.Length||d.Rows[row].At!=i.At)continue;
            // Strict chronological advancement, no read of current or future bar's H/L/C.
            if(active.Count==0)cursor=row;
            while(cursor<row){
                if(active.Count==0){cursor=row;break;}
                var b=d.Rows[cursor++];
                for(int k=active.Count-1;k>=0;k--){var o=active[k].Step(b);if(o!=null){completed.Add(o);active.RemoveAt(k);}}
            }
            while(j+1<rg.Count&&rg[j+1].Available<=i.At)j++;int regime=j>=0?rg[j].Regime:0;
            var past=completed.Where(q=>q.Closed<i.At).OrderBy(q=>q.Entry).ToArray();
            int days=Math.Min(48,past.Select(q=>q.Entry.Date).Distinct().Count());
            var scores=new List<Score>();int pick=0;double best=regime==3?.075:.025;
            for(int k=1;k<configs.Length;k++){
                var normal=Lower(past,k*2,regime);var stress=Lower(past,k*2+1,regime);
                double score=Math.Min(normal.Lower,stress.Lower);bool ok=days>=24&&normal.Same>=6&&score>(regime==3?.075:.025);
                scores.Add(new(k,days,normal.Same,normal.Lower,stress.Lower,ok));
                if(ok&&score>best){best=score;pick=k;}
            }
            var c=configs[pick];choices.Add((symbol,i.At),new(i.At,symbol,regime,pick,c.Stop,c.Target,scores.ToArray()));
            active.Add(new(i,configs,d.Rows[row],xau,regime,be));cursor=row;
        }
        // Complete pending shadow pairs for post-decision evaluation only.
        // No choices are recomputed and no future result enters a previous score.
        while(cursor<d.Rows.Length&&active.Count>0){
            var bar=d.Rows[cursor++];
            for(int k=active.Count-1;k>=0;k--){var o=active[k].Step(bar);if(o!=null){completed.Add(o);active.RemoveAt(k);}}
        }
        File.WriteAllText(Path.Combine(folder!,symbol+"_contract_shadow_evidence.json"),JsonSerializer.Serialize(new{Configs=configs,Completed=completed.OrderBy(z=>z.Entry),Censored=active.Count}));
        Console.WriteLine(symbol+"_INCUMBENT_CONTRACT_ROUTER decisions="+choices.Values.Count(q=>q.Symbol==symbol)+" alternatives="+choices.Values.Count(q=>q.Symbol==symbol&&q.Pick>0));
    }
    public static void Build(Data x,Data e,Tape xt,Tape et,ResearchCase p,string output){
        choices.Clear();applied.Clear();original=p with{};folder=Path.GetDirectoryName(output);
        if(!Enabled)return;
        BuildOne(x,xt,true,new[]{new Parameters(p.XauStop,p.XauTarget),new Parameters(p.XauStop,5.5),new Parameters(p.XauStop,7),new Parameters(2.0,p.XauTarget),new Parameters(2.8,p.XauTarget),new Parameters(2.8,7)},p.EurBE);
        BuildOne(e,et,false,new[]{new Parameters(p.EurStop,p.EurTarget),new Parameters(p.EurStop,8),new Parameters(p.EurStop,6),new Parameters(1.0,p.EurTarget),new Parameters(1.15,8)},p.EurBE);
        File.WriteAllText(Path.Combine(folder!,"contract_router_decisions.json"),JsonSerializer.Serialize(choices.Values.OrderBy(z=>z.At).ThenBy(z=>z.Symbol,StringComparer.Ordinal)));
    }
    public static void Apply(string symbol,DateTime at,bool incumbent){
        if(!Enabled)return;
        if(original==null)throw new Exception("CONTRACT_ROUTER_NOT_READY");
        Choice? q=null;if(incumbent)choices.TryGetValue((symbol,at),out q);
        int pick=q?.Pick??0;
        if(symbol=="XAUUSD"){
            double sl=q?.Stop??original.XauStop,tp=q?.Target??original.XauTarget;
            RP.C=RP.C with{XauStop=sl,XauTarget=tp};applied.Add(new(at,symbol,pick,sl,tp,incumbent));
        }else if(symbol=="EURUSD"){
            double sl=q?.Stop??original.EurStop,tp=q?.Target??original.EurTarget;
            RP.C=RP.C with{EurStop=sl,EurTarget=tp};applied.Add(new(at,symbol,pick,sl,tp,incumbent));
        }
    }
    public static void Finish(){
        if(Enabled)File.WriteAllText(Path.Combine(folder!,"contract_router_applied.json"),JsonSerializer.Serialize(applied));
    }
}

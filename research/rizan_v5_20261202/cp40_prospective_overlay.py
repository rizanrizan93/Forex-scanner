"""CP40: fresh prospective seed source and narrow full FAST10 opt-in.
This is an experiment, not a production strategy. Never use archived admission masks.
"""
from pathlib import Path
import sys,shutil
root=Path(sys.argv[1]); seed=Path(sys.argv[2])
def edit(p,a,b):
 s=p.read_text()
 if s.count(a)!=1:raise ValueError(("CP40_ANCHOR",p.name,a[:150],s.count(a)))
 p.write_text(s.replace(a,b))
p=root/'native_replay/CP34BExecution.cs'
edit(p,'"ACCEL10_FAST"=>"ACCEL10_FAST",_=>throw','"ACCEL10_FAST"=>"ACCEL10_FAST","STATIC08_FAST10"=>"STATIC08_FAST10",_=>throw')
edit(p,'  if(!FullReference)return;\n  string expected=', '''  if(!FullReference)return;
  if(FullMode=="STATIC08_FAST10"&&(Environment.GetEnvironmentVariable("RESEARCH_CP40_PROSPECTIVE")!="1"||
       global::SeedSettings.Current?.Base!=40040||global::SeedSettings.Current?.HandoffGate!="D1_756"))
    throw new ArgumentException("CP40_REQUIRES_FRESH_PROSPECTIVE_SEED");
  string expected=''')
p=root/'native_replay/V5ReplayGate.cs'
edit(p,'CP39Policy.IsFast(cp33DynamicFactor)&&(!DiagnosticWallet.Enabled||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40")','CP39Policy.IsFast(cp33DynamicFactor)&&((!DiagnosticWallet.Enabled&&!fullReference)||Environment.GetEnvironmentVariable("RESEARCH_ENTRY_MARGIN")!="0.40")')
# Retain existing native growth brain, all hard risk gates, actual chronological handoff.
p=seed/'ProspectiveSeedSelector.cs'
edit(p,'readonly int window,min;readonly double threshold;','readonly int window,min;readonly double threshold;readonly SeedContract? fixedContract;')
edit(p,'public ProspectiveSeedSelector(int window=12,int min=6,double threshold=.025){','public ProspectiveSeedSelector(int window=12,int min=6,double threshold=.025,SeedContract? fixedContract=null){')
edit(p,'this.window=window;this.min=min;this.threshold=threshold;','this.window=window;this.min=min;this.threshold=threshold;this.fixedContract=fixedContract;')
edit(p,'var c=Contract(r.Id);','var c=fixedContract??Contract(r.Id);')
p=seed/'Program.cs'
s=p.read_text()
start=s.index(' static (SeedDecision[] Decisions,SeedSettlement[] Settlements) RunSelector(')
end=s.index(' static void Main(',start)
s=s[:start]+r'''
 static readonly SeedContract[] Contracts={new(1,4,3,.75,5,240),new(2,4,3,1.25,5,240),new(2,5,4,1.25,8,480)};
 sealed record Choice(SeedDecision Decision,int Contract);
 static Choice[] RunSelector(string file,SeedRaw[] raw,int symbol,DateTime cutoff){
   var selectors=Contracts.Select(c=>new ProspectiveSeedSelector(fixedContract:c)).ToArray();
   var groups=raw.Where(z=>z.Symbol==symbol&&z.At<cutoff).OrderBy(z=>z.At).ThenBy(z=>z.Id).GroupBy(z=>z.At).Select(g=>(At:g.Key,Rows:g.ToArray())).ToArray();
   var decisions=new List<Choice>();int i=0;var start=D("2012-01-01");
   foreach(string line in File.ReadLines(file).Skip(1)){
     var p=line.Split(',');var t=D(p[0]);if(t<start)continue;if(t>=cutoff)break;
     if(i<groups.Length&&groups[i].At<t)throw new Exception("missing raw candidate entry minute");
     var candidates=i<groups.Length&&groups[i].At==t?groups[i++].Rows:Array.Empty<SeedRaw>();
     double spread=symbol==0?.00001:Math.Max(0,F(p[5]));
     var quote=new SeedQuote(t,F(p[1]),F(p[2]),F(p[3]),F(p[4]),spread);
     // All three contracts learn from their own completed two-cost shadows,
     // including unselected ones. No current bar outcome enters its selection.
     var ranked=new List<Choice>();
     for(int k=0;k<selectors.Length;k++)
       ranked.AddRange(selectors[k].Advance(quote,candidates).Select(x=>new Choice(x,k)));
     var best=ranked.Where(x=>x.Decision.Admitted).OrderByDescending(x=>x.Decision.Score)
       .ThenBy(x=>x.Decision.Family).ThenBy(x=>x.Contract).FirstOrDefault();
     if(best!=null)decisions.Add(best);
   }
   if(i!=groups.Length)throw new Exception("unconsumed raw candidates");
   return decisions.ToArray();
 }
 static Choice[] AllChoices(string e,string x,SeedRaw[] raw,DateTime stop)=>RunSelector(e,raw,0,stop).Concat(RunSelector(x,raw,1,stop)).OrderBy(z=>z.Decision.At).ThenBy(z=>z.Decision.Symbol).ToArray();
 static void Prospective(string eur,string xau,string output,DateTime full){
   var raw=Build(eur,xau,full);
   var all=AllChoices(eur,xau,raw,full);
   var audit=new List<object>();
   foreach(var early in new[]{D("2016-01-01"),D("2020-01-01")}){
    if(early>=full)continue;
    var pr=Build(eur,xau,early);
    if(!pr.SequenceEqual(raw.Where(x=>x.At<early)))throw new Exception("CP40 raw prefix mismatch");
    var choices=AllChoices(eur,xau,pr,early);
    if(!choices.SequenceEqual(all.Where(z=>z.Decision.At<early)))throw new Exception("CP40 choice prefix mismatch");
    audit.Add(new{Cutoff=early,Raw=pr.Length,Chosen=choices.Length,Exact=true});
   }
   File.WriteAllText(output,JsonSerializer.Serialize(new{Classification="CP40_PROSPECTIVE_SEED_ONLY_NO_RETROSPECTIVE_MASK",Cutoff=full,Raw=raw.Length,Choices=all,Prefix=audit,RawByFamily=raw.GroupBy(z=>z.Id).Select(g=>new{Family=g.Key,Count=g.Count()}).ToArray()}));
   Console.WriteLine(JsonSerializer.Serialize(new{Raw=raw.Length,Selected=all.Length,Prefix=audit}));
 }
 static void Main(string[] args){
  if(args.Length!=4)throw new ArgumentException("EUR.csv XAU.csv output.json cutoff");
  Prospective(args[0],args[1],args[2],D(args[3]));
 }
}
'''
p.write_text(s)
print("CP40_PROSPECTIVE_SOURCE_AND_FULL_FAST10_APPLIED")

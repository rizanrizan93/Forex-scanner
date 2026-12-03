"""CP36 isolated portfolio-first growth sizing overlay after CP33E.
Keep all original authority, post-cost, portfolio stress and margin constraints.
"""
import argparse,shutil
from pathlib import Path
def edit(s,a,b):
 if s.count(a)!=1:raise ValueError(("CP36_ANCHOR",a[:100],s.count(a)))
 return s.replace(a,b)
FIXTURE=r'''
int cp36Checks=checks;
foreach(string cp36Mode in new[]{"PORTFOLIO10","ACCEL10","ACCEL10_FAST"}){
 double prev=.10;
 foreach(string cp36Symbol in new[]{"XAUUSD","EURUSD","BTCUSD"}){
  prev=.10;
  for(int i=0;i<10000;i++){
   double dd=i/10000d,e=10000*(1-dd);
   double cap=CP33EExposure.Cap(cp36Mode,cp36Symbol,10000,dd,e);
   Check(cap>=.04&&cap<=.10&&cap<=prev+1e-12,"CP36 bounded monotone");
   Check(Math.Abs(cap-CP33EExposure.Cap(cp36Mode,cp36Symbol,10000,0,e))<1e-12,"CP36 mark parity");
   prev=cap;
  }
  Check(CP33EExposure.Cap(cp36Mode,cp36Symbol,10000,0,double.NaN)==0,"CP36 invalid");
 }
 Check(CP33EExposure.Cap(cp36Mode,"XAUUSD",10000,0,10000)==.10,"CP36 full budget at peak");
}
Check(Math.Abs(CP33EExposure.Cap("ACCEL10","XAUUSD",10000,.25,7500)-.04)<1e-12,"CP36 floor");
Check(Math.Abs(CP33EExposure.Cap("ACCEL10_FAST","XAUUSD",10000,.15,8500)-.04)<1e-12,"CP36 fast floor");
var cp36Rng=new Random(36122026);
var cp36Cfg=new GrowthSlotConfig(SymbolStressCap:.10,UncappedPositions:true);
for(int i=0;i<20000;i++){
 double e=10000*(.551+.449*cp36Rng.NextDouble()),m=cp36Rng.Next(0,4000),risk=cp36Rng.Next(0,500),sr=risk*cp36Rng.NextDouble();
 var a=A(e,m,risk,p:50);var rs=new RiskState(10000,Math.Max(0,1-e/10000),false,t);
 var req=new GrowthCapacityInput("XAUUSD",100,1,100,1,10,.1,.2,sr,25);
 foreach(string arm in new[]{"PORTFOLIO10","ACCEL10","ACCEL10_FAST"}){
  double cap=CP33EExposure.Cap(arm,"XAUUSD",rs.Peak,rs.Drawdown,a.Equity);
  var cp36LocalCfg=cp36Cfg with{SymbolStressCap=cap};double u=GrowthEnvelope.Size(cp36LocalCfg,a,rs,req);
  Check(u>=0&&u<=GrowthEnvelope.Size(cp36Cfg,a,rs,req),"CP36 no portfolio loosening");
  if(u>0){
   double scale=GrowthEnvelope.Scale(rs.Drawdown),capital=Math.Min(a.Balance,a.Equity-u*req.EntryCostPerUnit);
   Check((a.OpenRisk+a.ReservedRisk+u*req.RiskPerUnit)*cp36LocalCfg.Stress<=capital*.10*scale+1e-8,"CP36 portfolio unchanged");
   Check(a.Margin+a.ReservedMargin+u*req.MarginPerUnit<=capital*.50*scale+1e-8,"CP36 margin unchanged");
   Check((req.SymbolOpenRisk+u*req.RiskPerUnit)*cp36LocalCfg.Stress<=capital*cap*scale+1e-8,"CP36 cp36Symbol unchanged");
  }
 }
}
Console.WriteLine($"PASS CP36 portfolio-first assertions={checks-cp36Checks}");
'''
if __name__=="__main__":
 p=argparse.ArgumentParser();p.add_argument("native_replay",type=Path);p.add_argument("--fixture-project",type=Path,required=True);a=p.parse_args()
 h=a.native_replay/"CP33DynamicSymbol.cs";z=a.native_replay/"CP33EExposure.cs"
 h.write_text(edit(h.read_text(),'  "XAU_ONLY_ADAPTIVE_CAP_MARGIN40"=>"XAU_ONLY_ADAPTIVE_CAP_MARGIN40",','  "XAU_ONLY_ADAPTIVE_CAP_MARGIN40"=>"XAU_ONLY_ADAPTIVE_CAP_MARGIN40",\n  "PORTFOLIO10"=>"PORTFOLIO10","ACCEL10"=>"ACCEL10","ACCEL10_FAST"=>"ACCEL10_FAST",'))
 s=edit(z.read_text(),'or "XAU_ONLY_ADAPTIVE_CAP_MARGIN40";','or "XAU_ONLY_ADAPTIVE_CAP_MARGIN40" or "PORTFOLIO10" or "ACCEL10" or "ACCEL10_FAST";')
 s=edit(s,'  if(symbol!="XAUUSD")return .04;','''  if(mode=="PORTFOLIO10")return .10;
  if(mode=="ACCEL10"||mode=="ACCEL10_FAST"){
   double markedDd=Math.Max(authorityDd,Math.Max(0,1-equity/peak));
   double width=mode=="ACCEL10"?.20:.10;
   return Math.Clamp(.10-.06*Math.Clamp((markedDd-.05)/width,0,1),.04,.10);
  }
  if(symbol!="XAUUSD")return .04;''')
 z.write_text(s)
 for f in (h,z):shutil.copy2(f,a.fixture_project/f.name)
 with (a.fixture_project/"Program.cs").open("a") as f:f.write(FIXTURE)
 print("CP36_PORTFOLIO_FIRST_PATCH_APPLIED")

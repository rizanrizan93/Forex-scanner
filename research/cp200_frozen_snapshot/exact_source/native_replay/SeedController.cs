using cAlgo.API;
using Rizan.Portfolio;
record SeedModule(int Id,int Sl,int Tp,int Hold,int Risk);
record SeedConfig(int Base,int Sl,int Tp,int Hold,int Trend,int Session,int Risk,int Universe,int Day,int Threshold,int Direction=0,bool SeedOnly=false,double HandoffEquity=0,SeedModule[]? Modules=null,double GuardStart=0,double GuardFactor=.5,double EntrySizingBuffer=0,string HandoffGate="off");
record SeedPoint(DateTime At,int Symbol,int Side,int Trend,double Atr,double Anchor);
static class SeedSettings {public static SeedConfig? Current;public static int LastYear;}
sealed class SeedController {
 readonly Host host;readonly SeedConfig? c;readonly double friction;readonly Action<HistoricalTrade> record;
 readonly Dictionary<DateTime,List<SeedPoint>> tape=new();readonly HashSet<long> recorded=new();readonly Dictionary<int,SeedModule> modules=new();readonly HashSet<int>? gateDays;int gateBlocks;
 static readonly double[] Stops={.35,.75,1.25},Targets={1.5,2,3,4,5,8},Risks={.02,.03,.04,.05,.06,.08},Thresholds={150,200,300,500};
 static readonly int[] Holds={30,60,120,240,480},Days={1,2,4},Universes={7,1,2,4,3,6,5};static readonly string[] Symbols={"EURUSD","XAUUSD","BTCUSD"};
 DateTime deadline,nextEntry,day;int count;double peak=100,dd;bool halted;int requests,unaffordable,postfillCloses,entries;DateTime? graduated;double graduationBalance;
 double Goal=>c!.HandoffEquity>100?c.HandoffEquity:Thresholds[c.Threshold];
 readonly CaaeShadowSelector? caae;bool caaeGrowth;int caaeBlocked;
 readonly List<object> caaeApplied=new();
 int caaeHistoryCursor;
 static bool Joint=>Environment.GetEnvironmentVariable("RESEARCH_CP180_JOINT")=="1";
 public bool Enabled=>c!=null;public bool GrowthEnabled=>Joint||c==null||(caae!=null?caaeGrowth:graduated!=null&&!c.SeedOnly);
 public void SelectCaae(DateTime at,bool idle){
  if(Joint||caae==null)return;
  bool next=caae.Advance(host.Server.TimeInUtc,host.Account.Equity,caaeGrowth,Goal);
  if(next==caaeGrowth)return;
  if(!idle){caaeBlocked++;return;}
  caaeGrowth=next;caaeApplied.Add(new{At=at,Growth=next,Equity=host.Account.Equity});
  Console.Error.WriteLine("CAAE_SWITCH "+at.ToString("O")+" Growth="+next+" Equity="+host.Account.Equity);
 }
 public IEnumerable<DateTime> SignalTimes=>tape.Keys;public bool Active=>host.Positions.Any(p=>p.Label.StartsWith("RZSEED|"));
 public SeedController(Host host,double friction,Action<HistoricalTrade> record){this.host=host;this.friction=friction;this.record=record;c=SeedSettings.Current;if(c==null)return;
  var shadowRoot=Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW");
  if(!string.IsNullOrEmpty(shadowRoot)){
   if(c.SeedOnly||c.HandoffGate!="off")throw new Exception("CAAE_REQUIRES_NATIVE_GROUPS_AND_NO_DATE_GATE");
   caae=new CaaeShadowSelector(shadowRoot,new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc));
  }if(c.Modules!=null){foreach(var m in c.Modules){if(m.Id<=0||m.Sl<0||m.Sl>=Stops.Length||m.Tp<0||m.Tp>=Targets.Length||m.Hold<0||m.Hold>=Holds.Length||m.Risk<0||m.Risk>3||!modules.TryAdd(m.Id,m))throw new Exception("INVALID_RESEARCH_SEED_MODULE");}}if(!double.IsFinite(c.EntrySizingBuffer)||c.EntrySizingBuffer<0||c.EntrySizingBuffer>.15)throw new Exception("INVALID_SEED_SIZING_BUFFER");if(!double.IsFinite(c.GuardStart)||c.GuardStart<0||c.GuardStart>=.6||!double.IsFinite(c.GuardFactor)||c.GuardFactor<=0||c.GuardFactor>1)throw new Exception("INVALID_RESEARCH_SEED_GUARD");
  string root=Environment.GetEnvironmentVariable("SEED_DATA")??throw new Exception("SEED_DATA_MISSING");
  if(c.HandoffGate!="off"){if(c.HandoffGate!="D1_504"&&c.HandoffGate!="D1_756")throw new Exception("INVALID_HANDOFF_GATE");gateDays=File.ReadAllLines(Path.Combine(root,"gate_"+c.HandoffGate+".txt")).Select(int.Parse).ToHashSet();if(gateDays.Count==0)throw new Exception("EMPTY_HANDOFF_GATE");}
  for(int sid=0;sid<3;sid++){if((Universes[c.Universe]&(1<<sid))==0)continue;using var r=new BinaryReader(File.OpenRead(Path.Combine(root,$"base{c.Base}_symbol{sid}.bin")));if(r.BaseStream.Length%40!=0)throw new Exception("SEED_TAPE_LAYOUT");
   while(r.BaseStream.Position<r.BaseStream.Length){long minute=r.ReadInt64();r.ReadInt32();int symbol=r.ReadInt32(),side=r.ReadInt32(),trend=r.ReadInt32();double atr=r.ReadDouble(),anchor=r.ReadDouble();var at=DateTime.UnixEpoch.AddMinutes(minute);
    if((at.Year<Period.StartYear||at.Year>SeedSettings.LastYear)||(trend&(1<<c.Trend))==0||c.Direction==1&&side<0||c.Direction==2&&side>0||!InSession(at,sid,c.Session))continue;
    if(symbol!=sid||!double.IsFinite(atr)||atr<=0)throw new Exception("SEED_TAPE_INVALID");if(c.Modules!=null&&!modules.ContainsKey(trend>>8))throw new Exception("UNKNOWN_RESEARCH_SEED_MODULE");
    if(!tape.TryGetValue(at,out var list))tape[at]=list=new();list.Add(new(at,symbol,side,trend,atr,anchor));
   }
  }
  foreach(var a in tape.Values)a.Sort((a,b)=>a.Symbol.CompareTo(b.Symbol));
 }
 static bool InSession(DateTime at,int s,int z)=>z==0?at.Hour<20:z==1?s==0?at.Hour>=7&&at.Hour<12:s==1?at.Hour>=12&&at.Hour<17:at.Hour<20:z==2?at.Hour>=7&&at.Hour<12:at.Hour>=12&&at.Hour<17;
 public void Observe(){if(c==null||(!Joint&&GrowthEnabled))return;peak=Math.Max(peak,host.Account.Equity);dd=Math.Max(dd,(peak-host.Account.Equity)/peak);}
 public void Manage(DateTime at){if(c==null||(!Joint&&graduated!=null))return;
  if((Joint||caae==null||!GrowthEnabled)&&Active&&at>=deadline)foreach(var p in host.Positions.Where(p=>p.Label.StartsWith("RZSEED|")).ToArray())if(!host.ClosePosition(p).IsSuccessful)throw new Exception("SEED_EXPIRY_CLOSE");
  if(caae==null){
   foreach(var h in host.History.Where(h=>h.Label.StartsWith("RZSEED|")&&!recorded.Contains(h.PositionId)).ToArray()){
    recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   }
  }else{
   int end=host.History.Count;
   if(end<caaeHistoryCursor)throw new Exception("CAAE_HISTORY_SHRANK");
   for(;caaeHistoryCursor<end;caaeHistoryCursor++){
    var h=host.History[caaeHistoryCursor];
    if(!h.Label.StartsWith("RZSEED|")||recorded.Contains(h.PositionId))continue;
    recorded.Add(h.PositionId);record(h);nextEntry=h.ClosingTime.AddMinutes(h.NetProfit<0?60:5);
   }
   // Switching is allowed only when the portfolio is flat; seed.Enter is disabled in growth.
   if(!Joint&&GrowthEnabled)return;
  }
  Observe();if(Active||(!Joint&&(graduated!=null||(caae!=null&&GrowthEnabled))))return;
  if(!Joint&&caae==null&&host.Account.Balance>=Goal&&host.Account.Equity>=Goal){if(gateDays==null||gateDays.Contains(at.Year*10000+at.Month*100+at.Day)){graduated=at;graduationBalance=host.Account.Balance;return;}gateBlocks++;}
  if((Environment.GetEnvironmentVariable("RESEARCH_SEED_NO_DD_HALT")!="1"&&dd>=.6)||host.Account.Balance<=0||host.Account.Equity<=0)halted=true;
 }
 static double Slip(int s,double p,double f)=>(s==0?.00001:s==1?.05:p*.0001)*f;
 static double Fee(int s,double p,double f)=>(s==0?.00003:s==1?.03:p*.0005)*f;
 public void Enter(DateTime at){if(c==null||(!Joint&&(GrowthEnabled||graduated!=null))||halted||Active||host.Positions.Count!=0||at<nextEntry||!host.PortfolioReady||!host.NoForeignExposure()||!tape.TryGetValue(at,out var signals))return;
  if(at.Date!=day){day=at.Date;count=0;}if(count>=Days[c.Day])return;
  foreach(var p in signals){if(!AdaptiveGrowthBrain.DonorAllow(Symbols[p.Symbol],at,p.Side,"S"))continue;int sl=c.Sl,tp=c.Tp,hold=c.Hold,riskIndex=c.Risk;if(c.Modules!=null){var m=modules[p.Trend>>8];sl=m.Sl;tp=m.Tp;hold=m.Hold;riskIndex=m.Risk;}var sym=host.Symbols.GetSymbol(Symbols[p.Symbol]);if(!sym.MarketHours.IsOpened(host.Server.TimeInUtc))continue;if(p.Symbol==2&&(at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=BrokerCalendar.CloseHour-1))continue;int sign=p.Side;double bid=sym.Bid,spread=sym.Ask-bid,entry=(sign>0?sym.Ask:bid)+sign*Slip(p.Symbol,bid,friction),anchor=p.Anchor+(sign<0?spread:0);
   if(sign*(bid-p.Anchor)<=0)continue;
   double distance=Math.Max(Math.Max(Stops[sl]*p.Atr,sign*(entry-anchor)),p.Symbol==0?.00005:p.Symbol==1?.5:1),stop=entry-sign*distance,target=entry+sign*Targets[tp]*distance;
   double ef=Fee(p.Symbol,entry,friction),xf=Fee(p.Symbol,target,friction),funding=p.Symbol==2?entry*.0003*Holds[hold]/1440d*friction:0;
   double perRisk=distance+ef+xf+Slip(p.Symbol,bid,friction)+funding,entryCost=spread+Slip(p.Symbol,bid,friction)+ef;
   if((Targets[tp]*distance-ef-xf-Slip(p.Symbol,bid,friction))/perRisk<.8)continue;
   double reference=Math.Min(host.Account.Balance,host.Account.Equity),risk=Risks[riskIndex],marginUnit=sym.GetEstimatedMargin(sign>0?TradeType.Buy:TradeType.Sell,sym.VolumeInUnitsMin)/sym.VolumeInUnitsMin;
   if(c.GuardStart>0&&peak>0&&(peak-host.Account.Equity)/peak>=c.GuardStart)risk*=c.GuardFactor;
   double units=sym.NormalizeVolumeInUnits((1-c.EntrySizingBuffer)*Math.Min(sym.VolumeInUnitsMax,Math.Min(reference*risk/(perRisk+risk*entryCost),reference*.5/(marginUnit+.5*entryCost))),RoundingMode.Down);
   if(units<sym.VolumeInUnitsMin){unaffordable++;continue;}
   deadline=new[]{at.AddMinutes(Holds[hold]),at.Date.AddHours(20)}.Min();if(p.Symbol==2&&at.DayOfWeek==DayOfWeek.Friday)deadline=new[]{deadline,at.Date.AddHours(BrokerCalendar.CloseHour).AddMinutes(-30)}.Min();requests++;
   var result=host.Send(sign>0?TradeType.Buy:TradeType.Sell,sym.Name,units,$"RZSEED|{at.Ticks}|0|{requests}",distance/sym.PipSize,Targets[tp]*distance/sym.PipSize,"annual seed research");
   count++;if(!result.IsSuccessful||result.Position==null){nextEntry=host.Server.TimeInUtc.AddMinutes(5);return;}
   var pos=result.Position;entries++;
   if(!host.Protect(pos,stop,target,ProtectionType.Absolute).IsSuccessful)throw new Exception("SEED_PROTECTION_FAILED");
   double actualRisk=pos.VolumeInUnits*(Math.Max(0,sign*(pos.EntryPrice-stop))+Fee(p.Symbol,pos.EntryPrice,friction)+Fee(p.Symbol,stop,friction)+Slip(p.Symbol,bid,friction)+funding);
   if(actualRisk>reference*risk+1e-8||host.Account.Margin>host.Account.Equity*.5+1e-8||sign*(target-(sign>0?sym.Bid:sym.Ask))<=0||sign*((sign>0?sym.Bid:sym.Ask)-stop)<=0){postfillCloses++;if(!host.ClosePosition(pos).IsSuccessful)throw new Exception("SEED_POSTFILL_CLOSE_FAILED");}
   Manage(host.Server.TimeInUtc);return;
  }
 }
 public object Audit()=>new{Enabled,c,HandoffEquity=c==null?0:Goal,Entries=entries,Requests=requests,UnaffordableMinLot=unaffordable,PostfillBudgetCloses=postfillCloses,GraduatedUtc=graduated,GraduationBalance=graduationBalance,GrowthEnabled,Halted=halted,HandoffGate=c?.HandoffGate??"off",HandoffGateBlocks=gateBlocks,SeedMaxEquityDDPct=dd*100,SignalTimes=tape.Count,CaaeSelection=caae?.Audit(),CaaeApplied=caaeApplied,CaaeBusyBlocks=caaeBlocked};
}

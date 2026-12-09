"""CP134B: isolate reversible admission in the native replay driver.
No strategy entry/exit, signal, position-sizing formula, or native execution edits.
Existing strategy-local risk/halt policy retained. Default mode unchanged."""
import sys,pathlib,shutil
root=pathlib.Path(sys.argv[1])/'native_replay'
shutil.copy2(pathlib.Path(__file__).with_name('CaaeShadowSelector.cs'),root/'CaaeShadowSelector.cs')
def edit(file,old,new):
 p=root/file;s=p.read_text();assert s.count(old)==1,(file,old,s.count(old));p.write_text(s.replace(old,new))
edit('SeedController.cs','public bool Enabled=>c!=null;public bool GrowthEnabled=>c==null||graduated!=null&&!c.SeedOnly;',
'''readonly CaaeShadowSelector? caae;bool caaeGrowth;int caaeBlocked;
 readonly List<object> caaeApplied=new();
 public bool Enabled=>c!=null;public bool GrowthEnabled=>c==null||(caae!=null?caaeGrowth:graduated!=null&&!c.SeedOnly);
 public void SelectCaae(DateTime at,bool idle){
  if(caae==null)return;
  bool next=caae.Advance(at);
  if(next==caaeGrowth)return;
  if(!idle){caaeBlocked++;return;}
  caaeGrowth=next;caaeApplied.Add(new{At=at,Growth=next,Equity=host.Account.Equity});
  Console.Error.WriteLine("CAAE_SWITCH "+at.ToString("O")+" Growth="+next+" Equity="+host.Account.Equity);
 }''')
edit('SeedController.cs','c=SeedSettings.Current;if(c==null)return;','''c=SeedSettings.Current;if(c==null)return;
  var shadowRoot=Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW");
  if(!string.IsNullOrEmpty(shadowRoot)){
   if(c.SeedOnly||c.HandoffGate!="off")throw new Exception("CAAE_REQUIRES_NATIVE_GROUPS_AND_NO_DATE_GATE");
   caae=new CaaeShadowSelector(shadowRoot,new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc));
  }''')
edit('SeedController.cs','Observe();if(Active||graduated!=null)return;','Observe();if(Active||graduated!=null||(caae!=null&&GrowthEnabled))return;')
edit('SeedController.cs','if(host.Account.Balance>=Goal&&host.Account.Equity>=Goal){','if(caae==null&&host.Account.Balance>=Goal&&host.Account.Equity>=Goal){')
edit('SeedController.cs','SeedMaxEquityDDPct=dd*100,SignalTimes=tape.Count','SeedMaxEquityDDPct=dd*100,SignalTimes=tape.Count,CaaeSelection=caae?.Audit(),CaaeApplied=caaeApplied,CaaeBusyBlocks=caaeBlocked')
edit('Replay.cs','host.Mark();host.Btc?.Manage(phaseTime);RecordBtc();','''host.Mark();host.Btc?.Manage(phaseTime);RecordBtc();
   if(Environment.GetEnvironmentVariable("RESEARCH_CAAE_SHADOW") is {Length:>0})
    seed.SelectCaae(at,host.Positions.Count==0&&legs.All(l=>!l.Active&&l.Basket==null&&l.Acks.Count==0)&&!addon.Active&&host.Btc?.ResearchBatchQueued!=true&&host.Btc?.ResearchExitPending!=true&&host.Btc?.ResearchFaulted!=true&&host.PortfolioReady&&host.NoForeignExposure());''')
print("CAAE_CP134B_ADMISSION_ONLY_PATCH_APPLIED")

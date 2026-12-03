"""CP34B native research-only overlay. Applied only to the temporary pinned replay tree."""
import sys
from pathlib import Path
root=Path(sys.argv[1])
src=Path(__file__).resolve().parent
helper="using System;\nusing System.Collections.Generic;\nusing System.Linq;\nusing Rizan.CP34B;\nnamespace Rizan.Portfolio;\ninternal static class CP34BExecution {\n internal static bool Enabled {\n  get { var s=Environment.GetEnvironmentVariable(\"RESEARCH_CP34B_BTC\")??\"0\";return s switch{\"0\"=>false,\"1\"=>true,_=>throw new ArgumentException(\"INVALID_CP34B_FLAG\")}; }\n }\n internal static bool IsRecovered(string origin)=>origin is \"CP34B_SWEEP20\" or \"CP34B_EMA20\" or \"CP34B_COMPRESS24\";\n internal static double Multiplier(string origin)=>origin switch{\"CP34B_EMA20\"=>2,\"CP34B_SWEEP20\" or \"CP34B_COMPRESS24\"=>1.5,_=>throw new ArgumentException(\"UNKNOWN_RECOVERED_ORIGIN\")};\n internal static double Stop(string origin,double atr,double fallback)=>IsRecovered(origin)?Multiplier(origin)*atr:fallback;\n internal static double Target(string origin,double fallback)=>IsRecovered(origin)?10:fallback;\n internal static double Hours(string origin,double fallback)=>IsRecovered(origin)?(origin==\"CP34B_EMA20\"?128:72):fallback;\n internal static bool Cooldown(DateTime lastFlat,DateTime now)=>lastFlat==default||now>=lastFlat.AddHours(6);\n internal static IEnumerable<RecoveredBtcRouter.Bar> HoursFromMinutes(IEnumerable<BtcBar> source){\n  DateTime prev=default,at=default;double o=0,h=0,l=0,c=0;int n=0;\n  foreach(var b in source){\n   if(b.Count!=1||b.At.Kind!=DateTimeKind.Utc||b.At.Second!=0||b.At.Millisecond!=0||(prev!=default&&b.At!=prev.AddMinutes(1))||(prev==default&&(b.At.Minute!=0||b.At.Hour%4!=0)))throw new ArgumentException(\"CP34B_M1_GAP_OR_ALIGNMENT\");\n   if(n==0){at=b.At;o=b.Open;h=b.High;l=b.Low;}else{h=Math.Max(h,b.High);l=Math.Min(l,b.Low);}c=b.Close;prev=b.At;\n   if(++n==60){yield return new(at,o,h,l,c);n=0;}\n  }\n }\n internal static void SelfTest(){\n  foreach(var f in new[]{\"CP34B_SWEEP20\",\"CP34B_EMA20\",\"CP34B_COMPRESS24\"}){\n   if(!IsRecovered(f)||!EntryFamilies.ValidBtcOrigin(f)||!EntryFamilies.IsAdded(f)||Stop(f,2,123)!=(f==\"CP34B_EMA20\"?4:3)||Target(f,18)!=10||Hours(f,8)!=(f==\"CP34B_EMA20\"?128:72))throw new Exception(\"CP34B_CONTRACT\");\n  }\n  if(Stop(\"INCUMBENT\",2,4)!=4||Target(\"INCUMBENT\",18)!=18||Hours(\"INCUMBENT\",8)!=8)throw new Exception(\"CP34B_LEGACY_CONTRACT\");\n  var t=new DateTime(2020,1,1,0,0,0,DateTimeKind.Utc);if(Cooldown(t,t.AddHours(6).AddTicks(-1))||!Cooldown(t,t.AddHours(6)))throw new Exception(\"CP34B_COOLDOWN\");\n  var m=Enumerable.Range(0,121).Select(i=>new BtcBar(t.AddMinutes(i),100+i,101+i,99+i,100.5+i)).ToArray();\n  var h=HoursFromMinutes(m).ToArray();if(h.Length!=2||h[0].Open!=100||h[0].High!=160||h[0].Low!=99||h[0].Close!=159.5)throw new Exception(\"CP34B_AGGREGATE\");\n  try{HoursFromMinutes(m.Take(10).Concat(m.Skip(11))).ToArray();throw new InvalidOperationException(\"CP34B_GAP_NOT_BLOCKED\");}catch(ArgumentException){}\n  Console.WriteLine(\"PASS CP34B recovered execution contract, legacy fallback, cooldown and M1 aggregation fixtures\");\n }\n}\n"
edits={
  "source/EntryFamilies.cs": [
    [
      "origin==Incumbent||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32;",
      "origin==Incumbent||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32||CP34BExecution.IsRecovered(origin);",
      1
    ],
    [
      "origin==XauDisplacement||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32;",
      "origin==XauDisplacement||origin==BtcBreak40||origin==BtcBullCompress||origin==BtcH4Compress32||CP34BExecution.IsRecovered(origin);",
      1
    ]
  ],
  "native_replay/ResearchBtc.cs": [
    [
      "Console.WriteLine(\"NATIVE_SOURCE_BTC_TAPE primary=\"+before+\" total=\"+primary.Count);",
      "if(CP34BExecution.Enabled){\n   if(!global::Rizan.V5.DiagnosticWallet.Enabled||!V5ReplayGate.Enabled||!V5ReplayGate.GrowthEnabled)throw new ArgumentException(\"CP34B_REQUIRES_ISOLATED_V5_GROWTH\");\n   var raw=global::Rizan.CP34B.RecoveredBtcRouter.Build(CP34BExecution.HoursFromMinutes(data.Rows.Select(r=>new BtcBar(r.At,r.Open,r.High,r.Low,r.Close))));\n   int added=0,busyTimestamp=0,calendar=0,unavailable=0;\n   foreach(var s in raw){\n    var at=s.AvailableUtc;\n    if(at.DayOfWeek is DayOfWeek.Saturday or DayOfWeek.Sunday||(at.DayOfWeek==DayOfWeek.Friday&&at.Hour>=22)){calendar++;continue;}\n    int i=data.Lower(at);if(i<1||i>=data.Rows.Length||data.Rows[i].At!=at){unavailable++;continue;}\n    string origin=\"CP34B_\"+s.Origin;double atr=s.StopDistance/CP34BExecution.Multiplier(origin);\n    if(!double.IsFinite(atr)||atr<=0)throw new Exception(\"CP34B_INVALID_ATR\");\n    if(primary.TryAdd(at,new(at,s.Side,atr,data.Rows[i-1].Close,origin)))added++;else busyTimestamp++;\n   }\n   File.WriteAllText(output+\".cp34b_recovered.json\",JsonSerializer.Serialize(new{Raw=raw,Added=added,Collision=busyTimestamp,Calendar=calendar,Unavailable=unavailable}));\n   Console.WriteLine($\"CP34B_RECOVERED raw={raw.Count} added={added} collision={busyTimestamp} calendar={calendar} unavailable={unavailable}\");\n  }\n  Console.WriteLine(\"NATIVE_SOURCE_BTC_TAPE primary=\"+before+\" total=\"+primary.Count);",
      1
    ]
  ],
  "source/BtcEngine.cs": [
    [
      "bool replay,restored,lockRepairRecoveryEligible;",
      "bool cp34bWasOwned;DateTime cp34bFlatAt;bool replay,restored,lockRepairRecoveryEligible;",
      1
    ],
    [
      "var owned=Owned.ToArray();\n        bool weekend=",
      "var owned=Owned.ToArray();\n        if(CP34BExecution.Enabled&&cp34bWasOwned&&owned.Length==0){cp34bFlatAt=now;cp34bWasOwned=false;}\n        bool weekend=",
      1
    ],
    [
      "state.Expiry=s.At.AddHours(s.Side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours);",
      "state.Expiry=s.At.AddHours(CP34BExecution.Hours(s.Origin,s.Side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours));",
      1
    ],
    [
      "state.EntryAt=s.At;state.EntryOrigin=s.Origin;int side=s.Side;",
      "if(CP34BExecution.IsRecovered(s.Origin)&&(!replay||!CP34BExecution.Enabled||!CP34BExecution.Cooldown(cp34bFlatAt,now)))return true;\n        state.EntryAt=s.At;state.EntryOrigin=s.Origin;int side=s.Side;",
      1
    ],
    [
      "dist=(side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop)*s.Atr;",
      "dist=CP34BExecution.Stop(s.Origin,s.Atr,(side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop)*s.Atr);",
      1
    ],
    [
      "state.Expiry=s.At.AddHours(side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours);",
      "state.Expiry=s.At.AddHours(CP34BExecution.Hours(s.Origin,side>0?RP.C.BtcBuyHours:RP.C.BtcSellHours));",
      1
    ],
    [
      "dist*(state.EntryOrigin==EntryFamilies.BtcH4Compress32?8d:(side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget))",
      "dist*CP34BExecution.Target(state.EntryOrigin,state.EntryOrigin==EntryFamilies.BtcH4Compress32?8d:(side>0?RP.C.BtcBuyTarget:RP.C.BtcSellTarget))",
      2
    ],
    [
      "if(result.Position!=null){var p=result.Position;",
      "if(result.Position!=null){if(CP34BExecution.IsRecovered(s.Origin))cp34bWasOwned=true;var p=result.Position;",
      1
    ],
    [
      "double dist=(side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop)*state.BatchAtr,value=",
      "double dist=CP34BExecution.Stop(state.EntryOrigin,state.BatchAtr,(side>0?RP.C.BtcBuyStop:RP.C.BtcSellStop)*state.BatchAtr),value=",
      1
    ]
  ],
  "native_replay/Replay.cs": [
    [
      "if(args.Length==1&&args[0]==\"--v3-selftest\")",
      "if(args.Length==1&&args[0]==\"--cp34b-selftest\"){CP34BExecution.SelfTest();return;}\nif(args.Length==1&&args[0]==\"--v3-selftest\")",
      1
    ]
  ]
}
for name,changes in edits.items():
 p=root/name
 s=p.read_text()
 for a,b,n in changes:
  if s.count(a)!=n:raise ValueError(("CP34B_ANCHOR",name,a[:120],s.count(a),n))
  s=s.replace(a,b)
 p.write_text(s)
p=src/'CP34BRecoveredBtcRouter.cs'
s=p.read_text()
anchor=' static IEnumerable<Bar> Read(string path){'
assert s.count(anchor)==1
(root/'native_replay/CP34BRecoveredBtcRouter.cs').write_text(s[:s.index(anchor)]+'}\n')
(root/'native_replay/CP34BExecution.cs').write_text(helper)
print("CP34B_NATIVE_EXECUTION_PATCH_APPLIED")

#!/usr/bin/env python3
"""Reuse the exact A6D admission path in historical native donor execution."""
import argparse
from pathlib import Path
import shutil


def replace(code, before, after):
    if code.count(before) != 1:
        raise ValueError(f"unexpected source near {before[:100]!r}")
    return code.replace(before, after, 1)


def update(native, name, edit):
    path = native / name
    path.write_text(edit(path.read_text()))


def qualification(code):
    code = replace(code, " sealed class Reader:IDisposable", " internal sealed class Reader:IDisposable")
    start = code.index(" sealed record Geometry(")
    end = code.index(" static void EmitAdmitted", start)
    code = code[:start] + code[end:]
    start = code.index(" static F3mSource15.Quote? Quote(")
    end = code.index(" internal static void RunIntegrated(", start)
    code = code[:start] + code[end:]
    start = code.index("  var orig=Modules(args[3]);")
    end = code.index("  using var e=new Reader(args[1],0);", start)
    code = code[:start] + """  Directory.CreateDirectory(args[5]);
  var admission=new F3mNativeSeedAdmission(args[3],args[4]);
  int[] raw=new int[2],admitted=new int[2],veto=new int[2];
""" + code[end:]
    start = code.index("   var signals=g.Open(Quote(em),Quote(xm));")
    end = code.index("   if(em.HasValue)e.Next();", start)
    code = code[:start] + """   admission.Open(em,xm,(s,d)=>{
    int sid=s.Symbol;
    Emit(rw[sid],s);raw[sid]++;
    if(d.Keep){EmitAdmitted(sw[sid],s,d.EncodedId);admitted[sid]++;}else veto[sid]++;
   });
   admission.Close(at.AddMinutes(1));
""" + code[end:]
    return replace(code, "raw,admitted,veto,settled,pending=books.Select(b=>b.Pending).ToArray()",
                   "raw,admitted,veto,settled=admission.Settled,pending=admission.Pending")


def controller(code):
    code = replace(code, " public IEnumerable<DateTime> SignalTimes=>tape.Keys;",
                   """ public string? NativeSeedManifest {get;}
 DateTime nativeAt;
 List<SeedPoint>? nativePoints;
 int nativeSignalTimes;
 public bool ReceiveNativeSeeds(DateTime at,IEnumerable<SeedPoint> candidates){
  if(NativeSeedManifest==null)throw new InvalidOperationException("Native seed input is disabled");
  nativeAt=at;
  nativePoints=null;
  foreach(var p in candidates){
   if(p.At!=at)throw new InvalidOperationException("Native seed timestamp mismatch");
   if(!MatchesSeedPolicy(p.At,p.Symbol,p.Side,p.Trend))continue;
   ValidateSeed(p.Symbol,p.Symbol,p.Trend,p.Atr);
   (nativePoints??=new List<SeedPoint>()).Add(p);
  }
  if(nativePoints==null)return false;
  nativePoints.Sort((a,b)=>a.Symbol.CompareTo(b.Symbol));
  nativeSignalTimes++;
  return true;
 }
 bool MatchesSeedPolicy(DateTime at,int sid,int side,int trend)=>
  at.Year>=Period.StartYear&&at.Year<=SeedSettings.LastYear&&(trend&(1<<c!.Trend))!=0
  &&(Universes[c.Universe]&(1<<sid))!=0
  &&!(c.Direction==1&&side<0||c.Direction==2&&side>0)&&InSession(at,sid,c.Session);
 void ValidateSeed(int expected,int symbol,int trend,double atr){
  if(symbol!=expected||!double.IsFinite(atr)||atr<=0)throw new Exception("SEED_TAPE_INVALID");
  if(c!.Modules!=null&&!modules.ContainsKey(trend>>8))throw new Exception("UNKNOWN_RESEARCH_SEED_MODULE");
 }
 List<SeedPoint>? SignalsAt(DateTime at)=>
  NativeSeedManifest!=null?(at==nativeAt?nativePoints:null):tape.GetValueOrDefault(at);
 public IEnumerable<DateTime> SignalTimes=>tape.Keys;""")
    code = replace(code, '  string root=global::NativeArmContext.GetSetting("SEED_DATA")',
                   """  NativeSeedManifest=global::NativeArmContext.GetSetting("RESEARCH_F3M_NATIVE_SEED");
  if(NativeSeedManifest!=null){
   if(c.Base!=40057||c.Modules==null||c.HandoffGate!="off"||(Universes[c.Universe]&4)!=0)
    throw new InvalidOperationException("Native CP117 requires its original modules and EUR/XAU universe");
   return;
  }
  string root=global::NativeArmContext.GetSetting("SEED_DATA")""")
    code = replace(code, "if((at.Year<Period.StartYear||at.Year>SeedSettings.LastYear)||(trend&(1<<c.Trend))==0||c.Direction==1&&side<0||c.Direction==2&&side>0||!InSession(at,sid,c.Session))continue;",
                   "if(!MatchesSeedPolicy(at,sid,side,trend))continue;")
    code = replace(code, 'if(symbol!=sid||!double.IsFinite(atr)||atr<=0)throw new Exception("SEED_TAPE_INVALID");if(c.Modules!=null&&!modules.ContainsKey(trend>>8))throw new Exception("UNKNOWN_RESEARCH_SEED_MODULE");',
                   "ValidateSeed(sid,symbol,trend,atr);")
    code = replace(code, "!tape.TryGetValue(at,out var signals))return;", "SignalsAt(at) is not { } signals)return;")
    return replace(code, "SignalTimes=tape.Count,", "SignalTimes=NativeSeedManifest!=null?nativeSignalTimes:tape.Count,")


def replay(code):
    return replace(code, "  while(feed.TryTakeNext(HistoricalWalletIdle,out var minute))AdvanceMarket(minute);",
                   """  if(seed.NativeSeedManifest is string seedManifest){
   using var inputs=new F3mHistoricalSeedInput(seedManifest);
   while(feed.TryTakeNext(false,out var minute)){
    bool hasSeed=seed.ReceiveNativeSeeds(minute.At,inputs.OpenAt(minute.At));
    if(!HistoricalWalletIdle||hasSeed||feed.HasScheduledSignal(minute.At))AdvanceMarket(minute);
    inputs.Close();
   }
  }else{
   while(feed.TryTakeNext(HistoricalWalletIdle,out var minute))AdvanceMarket(minute);
  }""")


def apply(root):
    native = root / "native_replay"
    update(native, "F3mSource15Qualification.cs", qualification)
    update(native, "F3mSeedTrial.cs", lambda code: replace(
        code, " internal int Pending=>pending.Count;", " internal bool IsOpen=>openAt!=default;\n internal int Pending=>pending.Count;"))
    update(native, "SeedController.cs", controller)
    update(native, "F3mHistoricalMarketFeed.cs", lambda code: replace(
        code, "    void Seek(DateTime at)", "    public bool HasScheduledSignal(DateTime at) => Array.BinarySearch(signalTimes, at) >= 0;\n\n    void Seek(DateTime at)"))
    update(native, "Replay.cs", replay)
    if (native / "F3mHistoricalWallets.cs").is_file():
        update(native, "F3mHistoricalWallets.cs", lambda code: replace(
            code, '            || arm.Settings.ContainsKey("BTC_SIGNAL_CACHE"))',
            '            || arm.Settings.ContainsKey("BTC_SIGNAL_CACHE")\n'
            '            || arm.Settings.ContainsKey("RESEARCH_F3M_NATIVE_SEED"))'))
    for file in ("F3mNativeSeedAdmission.cs", "F3mHistoricalSeedInput.cs"):
        shutil.copyfile(Path(__file__).with_name(file), native / file)
    print("A7 native A6D seed admission connected to the historical CP136A wallet")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)

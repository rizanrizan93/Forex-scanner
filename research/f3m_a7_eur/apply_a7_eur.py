#!/usr/bin/env python3
"""Install the historical EUR growth stream and its original-tape parity command."""
import argparse
from pathlib import Path
import shutil


def replace(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"unexpected source near {old[:90]!r}")
    return code.replace(old, new, 1)


def apply(root):
    native = root / "native_replay"
    replay = native / "Replay.cs"
    code = replay.read_text()
    anchor = 'if(args.Length>0&&args[0]=="--f3m-a3-receipt")'
    code = replace(code, anchor,
        'if(args.Length==3&&args[0]=="--f3m-a7-eur-growth")'
        '{F3mEurGrowthQualification.Run(args[1],int.Parse(args[2]));return;}\n' + anchor)
    code = replace(code, 'var etape=Data.EurTape(edata);',
        '''bool nativeEurGrowth=NativeArmContext.GetSetting("RESEARCH_F3M_NATIVE_EUR_GROWTH")=="1";
if(nativeEurGrowth&&(NativeArmContext.GetSetting("CP220F4_REFERENCE_ONLY")!="1"
   ||AdaptiveGrowthBrain.Enabled||AdaptiveGrowthBrain.HybridEnabled||AdaptiveGrowthBrain.DonorEnabled
   ||V3NativeAudit.Enabled||NativeArmContext.GetSetting("RESEARCH_CP199_PROVENANCE")=="1"))
 throw new InvalidOperationException("Native EUR growth is only qualified for historical donor controls");
var etape=nativeEurGrowth?new Tape(new(),new()):Data.EurTape(edata);''')
    code = replace(code, " public object Run(){\n",
        ''' readonly bool nativeEurGrowth=NativeArmContext.GetSetting("RESEARCH_F3M_NATIVE_EUR_GROWTH")=="1";

 F3mEurGrowth WarmNativeEur(){
  var input=new F3mEurGrowth();
  var start=new DateTime(Period.StartYear,1,1,0,0,0,DateTimeKind.Utc);
  foreach(var row in ed.Rows){
   if(row.At>=start)break;
   input.Open(row.At,row.Open);
   input.Close(row,row.At.AddMinutes(1));
  }
  return input;
 }

 public object Run(){
''')
    code = replace(code,
        '''  if(seed.NativeSeedManifest is string seedManifest){
   using var inputs=new F3mHistoricalSeedInput(seedManifest);
   while(feed.TryTakeNext(false,out var minute)){
    bool hasSeed=seed.ReceiveNativeSeeds(minute.At,inputs.OpenAt(minute.At));
    if(!HistoricalWalletIdle||hasSeed||feed.HasScheduledSignal(minute.At))AdvanceMarket(minute);
    inputs.Close();
   }''',
        '''  if(seed.NativeSeedManifest!=null||nativeEurGrowth){
   using var inputs=seed.NativeSeedManifest is string seedManifest?new F3mHistoricalSeedInput(seedManifest):null;
   var eurInput=nativeEurGrowth?WarmNativeEur():null;
   while(feed.TryTakeNext(false,out var minute)){
    bool hasSeed=inputs!=null&&seed.ReceiveNativeSeeds(minute.At,inputs.OpenAt(minute.At));
    var eurSignal=minute.Eur is Row eurOpen?eurInput?.Open(eurOpen.At,eurOpen.Open):null;
    if(!HistoricalWalletIdle||hasSeed||eurSignal!=null||feed.HasScheduledSignal(minute.At))
     AdvanceMarket(minute,eurSignal);
    if(minute.Eur is Row eurClose)eurInput?.Close(eurClose,eurClose.At.AddMinutes(1));
    inputs?.Close();
   }''')
    code = replace(code, " public void AdvanceMarket(F3mHistoricalMinute minute){",
                   " public void AdvanceMarket(F3mHistoricalMinute minute,SignalPoint? eurSignal=null){")
    code = replace(code, "try{AdvanceHistoricalMinute(minute);}", "try{AdvanceHistoricalMinute(minute,eurSignal);}")
    code = replace(code, " void AdvanceHistoricalMinute(F3mHistoricalMinute minute){",
                   " void AdvanceHistoricalMinute(F3mHistoricalMinute minute,SignalPoint? eurSignal){")
    code = replace(code, "SignalPoint? point=null;bool hasSignal=tape.Signals.TryGetValue(at,out point);",
                   "SignalPoint? point=null;bool hasSignal=!l.IsXau&&nativeEurGrowth"
                   "?(point=eurSignal)!=null:tape.Signals.TryGetValue(at,out point);")
    replay.write_text(code)
    wallets = native / "F3mHistoricalWallets.cs"
    if wallets.is_file():
        wallets.write_text(replace(wallets.read_text(),
            '            || arm.Settings.ContainsKey("RESEARCH_F3M_NATIVE_SEED"))',
            '            || arm.Settings.ContainsKey("RESEARCH_F3M_NATIVE_SEED")\n'
            '            || arm.Settings.GetValueOrDefault("RESEARCH_F3M_NATIVE_EUR_GROWTH") == "1")'))
    for name in ("F3mEurGrowth.cs", "F3mEurGrowthQualification.cs"):
        shutil.copyfile(Path(__file__).with_name(name), native / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)

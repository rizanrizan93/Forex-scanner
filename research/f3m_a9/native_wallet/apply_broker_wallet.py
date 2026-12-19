#!/usr/bin/env python3
"""Share native wallet accounting between the frozen replay and observed broker quotes."""
import argparse
from pathlib import Path
import shutil


def replace(code, old, new):
    if code.count(old) != 1:
        raise ValueError(f"Unexpected wallet source at {old[:90]!r}")
    return code.replace(old, new, 1)


def apply(root):
    native = root / "native_replay"
    replay = native / "Replay.cs"
    code = replace(replay.read_text(), "sealed class Simulation\n", "sealed partial class Simulation\n")
    first = "if(args.Length==3&&args[0]==\"--f3m-a7b-wallets\")"
    code = replace(code, first,
                   'if(args.Length==1&&args[0]=="--f3m-broker-wallet-selftest"){F3mBrokerWalletTests.Run();return;}\n' + first)
    code = replace(code, "  // Validation occurs before mutation. A mid-frame failure invalidates the arm.",
        """  if(brokerWallet)throw new InvalidOperationException("F3M_BROKER_WALLET_REQUIRES_QUOTES");
  // Validation occurs before mutation. A mid-frame failure invalidates the arm.""")
    code = replace(code, """ void AdvanceHistoricalMinute(F3mHistoricalMinute minute,SignalPoint? eurSignal){
  DateTime at=minute.At;""", """ void BeginWalletMinute(F3mHistoricalMinute minute,SignalPoint? eurSignal,F3mBrokerWalletOpening? observed=null){
  DateTime at=minute.At;""")
    old = """   ApplyFlows(at);DateTime phaseTime=_clock>at?_clock:at;SetClock(phaseTime);
   if(hx){var s=host.Symbols.GetSymbol("XAUUSD");s.Bid=Path(xr,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+xr.Spread;}
   if(he){var s=host.Symbols.GetSymbol("EURUSD");s.Bid=Path(er,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+er.Spread;}
   if(hb){AdvanceBtc(phaseTime);BtcMinute(at,btcRow);}"""
    new = """   ApplyFlows(at);DateTime phaseTime=observed?.Observed??(_clock>at?_clock:at);SetClock(phaseTime);
   if(observed is F3mBrokerWalletOpening broker){
    if(broker.Xau is F3mBrokerWalletQuote xau)SetBrokerQuote("XAUUSD",xau);
    if(broker.Eur is F3mBrokerWalletQuote eur)SetBrokerQuote("EURUSD",eur);
    if(broker.Btc is F3mBrokerWalletQuote btc)SetBrokerQuote("BTCUSD",btc);
   }else{
    if(hx){var s=host.Symbols.GetSymbol("XAUUSD");s.Bid=Path(xr,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+xr.Spread;}
    if(he){var s=host.Symbols.GetSymbol("EURUSD");s.Bid=Path(er,(int)(phaseTime-at).TotalSeconds,0);s.Ask=s.Bid+er.Spread;}
    if(hb)AdvanceBtc(phaseTime);
   }
   if(hb)BtcMinute(at,btcRow);"""
    code = replace(code, old, new)
    code = replace(code, "xt.Confirmations.GetValueOrDefault(ca)==(int)b.Side",
        "(observed.HasValue?observed.Value.XauConfirmation:xt.Confirmations.GetValueOrDefault(ca))==(int)b.Side")
    code = replace(code, "SignalPoint? point=null;bool hasSignal=!l.IsXau&&nativeEurGrowth?(point=eurSignal)!=null:tape.Signals.TryGetValue(at,out point);",
        """SignalPoint? point=null;
    bool hasSignal=observed is F3mBrokerWalletOpening opening?(point=l.IsXau?opening.XauSignal:opening.EurSignal)!=null
     :!l.IsXau&&nativeEurGrowth?(point=eurSignal)!=null:tape.Signals.TryGetValue(at,out point);""")
    old = """   if((ActiveMode=="M"||ActiveMode=="I"&&seed.GrowthEnabled)&&!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bt.TryGetValue(at,out var bs)&&"""
    code = replace(code, old, """   var bs=observed.HasValue?observed.Value.BtcSignal:bt.GetValueOrDefault(at);
   if((ActiveMode=="M"||ActiveMode=="I"&&seed.GrowthEnabled)&&!seed.Active&&EarlyAllows("BTCUSD")&&hb&&cfg.Btc&&bs!=null&&""")
    code = replace(code,
        '''   int xside=host.Xau==null?1:(int)(legs.First(l=>l.IsXau).Basket?.Side??1),eside=host.Eur==null?1:(int)(legs.First(l=>!l.IsXau).Basket?.Side??1);''',
        ''' }

 void AdvanceHistoricalMinute(F3mHistoricalMinute minute,SignalPoint? eurSignal){
   BeginWalletMinute(minute,eurSignal);
   DateTime at=minute.At;
   bool hx=minute.Xau.HasValue,he=minute.Eur.HasValue,hb=minute.Btc.HasValue;
   Row xr=minute.Xau.GetValueOrDefault(),er=minute.Eur.GetValueOrDefault();
   int xside=host.Xau==null?1:(int)(legs.First(l=>l.IsXau).Basket?.Side??1),eside=host.Eur==null?1:(int)(legs.First(l=>!l.IsXau).Basket?.Side??1);''')
    start = code.index("    Observe();foreach(var position in host.Positions.ToArray())")
    end = code.index("if(legs.All(l=>!l.Active)&&host.Positions.Count==0)break;", start)
    quote = code[start:end]
    code = code[:start] + "    ProcessWalletQuote(time,hx,he,hb);" + code[end:]
    close = """   }
   foreach(var l in legs)if(!l.Active)l.Set("_persistedRevision",(long)l.State.Revision);"""
    code = replace(code, close, """   }
   FinishWalletMinute(at);
 }

 void ProcessWalletQuote(DateTime time,bool hx,bool he,bool hb){
""" + quote + """
 }

 void FinishWalletMinute(DateTime at,DateTime certified=default){
   foreach(var l in legs)if(!l.Active)l.Set("_persistedRevision",(long)l.State.Revision);""")
    code = replace(code, 'walletEvidence?.Invoke(_clock>end?_clock:end,"equity",host.Account.Equity);',
        '''var available=_clock>end?_clock:end;
    walletEvidence?.Invoke(certified>available?certified:available,"equity",host.Account.Equity);''')
    code = replace(code, ' public object FinalizeReplay(){\n',
        ' public object FinalizeReplay(){\n  if(brokerWallet)throw new InvalidOperationException("F3M_BROKER_WALLET_REQUIRES_RECONCILIATION");\n')
    archive_snapshot = 'l.Set("_snapshot",cfg.Name=="STRICT_NO_MACRO"?null!:new X.ExternalSnapshot'
    code = replace(code, archive_snapshot,
        'if(observed.HasValue){if(observed.Value.XauSnapshot==null)continue;l.Set("_snapshot",observed.Value.XauSnapshot);}'
        'else '+archive_snapshot)
    replay.write_text(code)
    here = Path(__file__).parent
    for name in ("F3mBrokerWalletQuote.cs", "Simulation.BrokerWallet.cs", "F3mBrokerWalletTests.cs", "F3mBrokerShadowPortfolio.cs"):
        shutil.copyfile(here / name, native / name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    apply(parser.parse_args().source)

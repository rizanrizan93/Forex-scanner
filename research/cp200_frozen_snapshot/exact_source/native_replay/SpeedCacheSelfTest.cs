using System;
using cAlgo.API;
using System.Diagnostics;
static class SpeedCacheSelfTest {
 public static void Run(){
  var h=new Host();var rng=new Random(8962);
  string[] names={"XAUUSD","EURUSD","BTCUSD"};
  foreach(var name in names){var sym=h.Symbols.GetSymbol(name);sym.Leverage=200;sym.Bid=name=="BTCUSD"?40000:name=="XAUUSD"?2500:1.12;sym.Ask=sym.Bid*1.0001;}
  void Check(){
    h.MarkReference();long e=BitConverter.DoubleToInt64Bits(h.Account.Equity),m=BitConverter.DoubleToInt64Bits(h.Account.Margin);
    h.Mark();if(e!=BitConverter.DoubleToInt64Bits(h.Account.Equity)||m!=BitConverter.DoubleToInt64Bits(h.Account.Margin))throw new Exception("MARK_BITWISE_PARITY");
  }
  h.Account.Balance=1000000;Check();
  for(int n=0;n<2069;n++){
    string name=names[rng.Next(names.Length)];var sym=h.Symbols.GetSymbol(name);
    h.Positions.Add(new Position{SymbolName=name,VolumeInUnits=1+rng.NextDouble()*100000,EntryPrice=sym.Bid*(.99+.02*rng.NextDouble()),TradeType=rng.Next(2)==0?TradeType.Buy:TradeType.Sell});
    if(n%11==0)Check();
  }
  for(int j=0;j<100;j++){foreach(var name in names){var sym=h.Symbols.GetSymbol(name);sym.Bid*=.999+.002*rng.NextDouble();sym.Ask=sym.Bid*1.0001;}Check();}
  var sw=Stopwatch.StartNew();for(int j=0;j<20000;j++)h.MarkReference();sw.Stop();double old=sw.Elapsed.TotalMilliseconds;
  sw.Restart();for(int j=0;j<20000;j++)h.Mark();sw.Stop();double fast=sw.Elapsed.TotalMilliseconds;
  Console.WriteLine($"PASS V4 speed mark bitwise fixture; reference_ms={old:F2} optimized_ms={fast:F2} ratio={old/fast:F3}; microbenchmark only, not full replay speed");
 }
}

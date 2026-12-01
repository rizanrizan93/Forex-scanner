"""Replay-only experimental speed patch. No event skipping or order-policy changes.
Preserve summation and insertion order. Must pass matched financial parity before use.
"""
from pathlib import Path
import sys
d=Path(sys.argv[1])/'native_replay'
def edit(path,old,new):
    s=path.read_text()
    if s.count(old)!=1: raise RuntimeError((path,str(old)[:120],s.count(old)))
    path.write_text(s.replace(old,new))
p=d/'ApiStubs.cs'
old='public void Mark(){Account.Equity=Account.Balance+Positions.Sum(p=>{var sym=Symbols.GetSymbol(p.SymbolName);return (p.TradeType==TradeType.Buy?1:-1)*p.VolumeInUnits*((p.TradeType==TradeType.Buy?sym.Bid:sym.Ask)-p.EntryPrice);});Account.Margin=Positions.Sum(p=>Symbols.GetSymbol(p.SymbolName).GetEstimatedMargin(p.TradeType,p.VolumeInUnits));}'
edit(p,old,'''public void MarkReference(){Account.Equity=Account.Balance+Positions.Sum(p=>{var sym=Symbols.GetSymbol(p.SymbolName);return (p.TradeType==TradeType.Buy?1:-1)*p.VolumeInUnits*((p.TradeType==TradeType.Buy?sym.Bid:sym.Ask)-p.EntryPrice);});Account.Margin=Positions.Sum(p=>Symbols.GetSymbol(p.SymbolName).GetEstimatedMargin(p.TradeType,p.VolumeInUnits));}
 public void Mark(){
   if(Positions.Count==0){Account.Equity=Account.Balance;Account.Margin=0;return;}
   double pnl=0,margin=0;
   // Preserve list order and per-position arithmetic, including separate summation.
   foreach(var p in Positions){
      var sym=Symbols.GetSymbol(p.SymbolName);
      double v=(p.TradeType==TradeType.Buy?1:-1)*p.VolumeInUnits*((p.TradeType==TradeType.Buy?sym.Bid:sym.Ask)-p.EntryPrice);
      pnl+=v;
      margin+=sym.GetEstimatedMargin(p.TradeType,p.VolumeInUnits);
   }
   Account.Equity=Account.Balance+pnl;Account.Margin=margin;
 }''')
old='public class SymbolsCollection {readonly Dictionary<string,Symbol> items=new();public Symbol GetSymbol(string name){if(!items.TryGetValue(name,out var s))items[name]=s=new Symbol{Name=name};return s;}}'
edit(p,old,'''public class SymbolsCollection {
 readonly Dictionary<string,Symbol> items=new();
 Symbol? xau,eur,btc;
 public Symbol GetSymbol(string name){
    if(name=="XAUUSD"&&xau!=null)return xau;
    if(name=="EURUSD"&&eur!=null)return eur;
    if(name=="BTCUSD"&&btc!=null)return btc;
    if(!items.TryGetValue(name,out var s))items[name]=s=new Symbol{Name=name};
    if(name=="XAUUSD")xau=s;else if(name=="EURUSD")eur=s;else if(name=="BTCUSD")btc=s;
    return s;
 }
}''')
p=d/'Replay.cs'
edit(p,'readonly Dictionary<long,List<HistoricalTrade>> btcGroups=new();readonly HashSet<long> btcRecorded=new();','readonly Dictionary<long,List<HistoricalTrade>> btcGroups=new();readonly HashSet<long> btcRecorded=new();readonly List<long> pendingBtcGroups=new();')
edit(p,'if(!btcGroups.TryGetValue(signal,out var g))btcGroups[signal]=g=new();g.Add(h);','if(!btcGroups.TryGetValue(signal,out var g)){btcGroups[signal]=g=new();pendingBtcGroups.Add(signal);}g.Add(h);')
old='foreach(var kv in btcGroups){if(btcRecorded.Contains(kv.Key)||host.Btc?.ResearchBatchQueued==true||host.Positions.Any(p=>p.SymbolName=="BTCUSD"&&long.Parse(p.Label.Split(\'|\')[1])==kv.Key))continue;btcRecorded.Add(kv.Key);var g=kv.Value;ReplaySizing.Settle(g.Sum(t=>t.NetProfit));RecordV5(new(new DateTime(kv.Key,DateTimeKind.Utc),g.Max(t=>t.ClosingTime),"BTCUSD",g.Sum(t=>t.NetProfit),host.Account.Balance,g.Count,0,g.Count,bt.TryGetValue(new DateTime(kv.Key,DateTimeKind.Utc),out var src)?src.Origin:"BTC_SOURCE_UNKNOWN"));}'
new='''for(int i=0;i<pendingBtcGroups.Count;i++){
   long key=pendingBtcGroups[i];
   if(btcRecorded.Contains(key)){pendingBtcGroups.RemoveAt(i--);continue;}
   if(host.Btc?.ResearchBatchQueued==true||host.Positions.Any(p=>p.SymbolName=="BTCUSD"&&long.Parse(p.Label.Split('|')[1])==key))continue;
   btcRecorded.Add(key);var g=btcGroups[key];ReplaySizing.Settle(g.Sum(t=>t.NetProfit));RecordV5(new(new DateTime(key,DateTimeKind.Utc),g.Max(t=>t.ClosingTime),"BTCUSD",g.Sum(t=>t.NetProfit),host.Account.Balance,g.Count,0,g.Count,bt.TryGetValue(new DateTime(key,DateTimeKind.Utc),out var src)?src.Origin:"BTC_SOURCE_UNKNOWN"));
   pendingBtcGroups.RemoveAt(i--);
  }'''
edit(p,old,new)
old='''bool Crossed(int sec){
   foreach(var p in host.Positions){
    if(p.SymbolName=="XAUUSD"&&!hx||p.SymbolName=="EURUSD"&&!he||p.SymbolName=="BTCUSD"&&!hb)continue;
    double bid,spread;if(p.SymbolName=="BTCUSD"){
     var t=minute;int k=bd.Lower(t);if(k>=bd.Rows.Length||bd.Rows[k].At!=t||!BrokerCalendar.Open(t.AddSeconds(sec)))continue;
     bid=Path(bd.Rows[k],sec,0);spread=bid*.0005;
    }else{var row=p.SymbolName=="XAUUSD"?xr:er;bid=Path(row,sec,0);spread=row.Spread;}
    int side=p.TradeType==TradeType.Buy?1:-1;double exit=bid+(side<0?spread:0);'''
new='''bool Crossed(int sec){
   double xb=0,eb=0,bb=0,bs=0;bool xReady=false,eReady=false,bReady=false,bAvailable=false;
   foreach(var p in host.Positions){
    if(p.SymbolName=="XAUUSD"&&!hx||p.SymbolName=="EURUSD"&&!he||p.SymbolName=="BTCUSD"&&!hb)continue;
    double bid,spread;
    if(p.SymbolName=="BTCUSD"){
      if(!bReady){bReady=true;int k=bd.Lower(minute);bAvailable=k<bd.Rows.Length&&bd.Rows[k].At==minute&&BrokerCalendar.Open(minute.AddSeconds(sec));if(bAvailable){bb=Path(bd.Rows[k],sec,0);bs=bb*.0005;}}
      if(!bAvailable)continue;bid=bb;spread=bs;
    }else if(p.SymbolName=="XAUUSD"){if(!xReady){xb=Path(xr,sec,0);xReady=true;}bid=xb;spread=xr.Spread;}
    else{if(!eReady){eb=Path(er,sec,0);eReady=true;}bid=eb;spread=er.Spread;}
    int side=p.TradeType==TradeType.Buy?1:-1;double exit=bid+(side<0?spread:0);'''
edit(p,old,new)
p=d/'ReplayDiagnostics.cs'
edit(p,'maxPositions=Math.Max(maxPositions,positions.Count);maxSymbols=Math.Max(maxSymbols,positions.Select(p=>p.SymbolName).Distinct().Count());\n  maxGrossNotional=Math.Max(maxGrossNotional,positions.Sum(p=>p.VolumeInUnits*p.EntryPrice));',
'''maxPositions=Math.Max(maxPositions,positions.Count);
  if(positions.Count>0){
   int flags=0;HashSet<string>? other=null;double gross=0;
   foreach(var p in positions){flags|=p.SymbolName=="XAUUSD"?1:p.SymbolName=="EURUSD"?2:p.SymbolName=="BTCUSD"?4:0;if(p.SymbolName!="XAUUSD"&&p.SymbolName!="EURUSD"&&p.SymbolName!="BTCUSD"){other??=new();other.Add(p.SymbolName);}gross+=p.VolumeInUnits*p.EntryPrice;}
   int n=(flags&1)+((flags>>1)&1)+((flags>>2)&1)+(other?.Count??0);maxSymbols=Math.Max(maxSymbols,n);maxGrossNotional=Math.Max(maxGrossNotional,gross);
  }''')
print("REPLAY_SPEED_CACHE_V4_APPLIED; exact financial parity required")

using X=Rizan.Portfolio.Xau;
using E=Rizan.Portfolio.Eur;

sealed partial class Simulation
{
 bool brokerWallet;
 F3mBrokerWalletOpening? brokerMinute;
 DateTime brokerCertified, lastBrokerTick;

 public void InitializeBrokerShadow(DateTime cutoff){
  if(cutoff.Kind!=DateTimeKind.Utc)throw new ArgumentException("F3M_BROKER_WALLET_REQUIRES_UTC_CUTOFF");
  if(seed.Enabled&&seed.NativeSeedManifest==null)
   throw new InvalidOperationException("F3M_BROKER_WALLET_REQUIRES_STREAMING_SEEDS");
  Initialize(cutoff);
  brokerWallet=true;
  // A virtual fill observes current broker quotes. It cannot advance the clock or
  // sample a historical OHLC path during execution.
  host.BeforeMarketFill=null;
 }

 void RequireBrokerShadow(){
  if(!brokerWallet||lifecycle!=Lifecycle.Running)throw new InvalidOperationException("F3M_BROKER_WALLET_NOT_RUNNING");
 }

 void SetBrokerQuote(string name,F3mBrokerWalletQuote price){
  var symbol=host.Symbols.GetSymbol(name);
  symbol.Bid=price.Bid;symbol.Ask=price.Ask;
 }

 public void OpenBrokerMinute(F3mBrokerWalletOpening input,IEnumerable<SeedPoint>? seeds=null){
  RequireBrokerShadow();
  var at=input.Minute;
  if(brokerMinute.HasValue||at.Kind!=DateTimeKind.Utc||at.Ticks%TimeSpan.TicksPerMinute!=0
    ||at<=_lastDataAt||at>=historicalCutoff||input.Observed.Kind!=DateTimeKind.Utc
    ||input.Observed<at||input.Observed>=at.AddMinutes(1)||input.Observed<_clock||input.Observed<brokerCertified
    ||(input.Xau is null&&input.Eur is null&&input.Btc is null)
    ||(input.PreviousXau.HasValue&&(input.PreviousXau.Value.At.Kind!=DateTimeKind.Utc||input.PreviousXau.Value.At>=at))
    ||input.XauConfirmation is < -1 or > 1
    ||(input.EurSignal is not null&&(input.Eur is null||input.EurSignal.Signal is not E.Signal e||e.AtUtc!=at))
    ||(input.XauSignal is not null&&(input.Xau is null||input.XauSignal.Signal is not X.Signal x||x.AtUtc!=at))
    ||(input.BtcSignal is not null&&(input.Btc is null||input.BtcSignal.At!=at)))
   throw new ArgumentException("F3M_INVALID_BROKER_WALLET_OPEN");
  input.Eur?.Check(at,input.Observed);input.Xau?.Check(at,input.Observed);input.Btc?.Check(at,input.Observed);
  var frame=new F3mHistoricalMinute(at,input.Xau?.OpeningRow(at,input.XauRoll,input.XauBuyOk,input.XauSellOk),
   input.Eur?.OpeningRow(at),input.Btc?.OpeningRow(at),input.PreviousXau);
  try{
   if(seed.NativeSeedManifest!=null)seed.ReceiveNativeSeeds(at,seeds??Array.Empty<SeedPoint>());
   BeginWalletMinute(frame,input.EurSignal,input);
   lastBrokerTick=new[]{input.Xau?.At,input.Eur?.At,input.Btc?.At}.Max()!.Value;
   brokerMinute=input;
  }catch{lifecycle=Lifecycle.Faulted;throw;}
 }

 public void AdvanceBrokerQuote(string symbol,F3mBrokerWalletQuote quote,DateTime observed){
  RequireBrokerShadow();
  if(brokerMinute is not F3mBrokerWalletOpening input||observed.Kind!=DateTimeKind.Utc
    ||observed<_clock||observed>=input.Minute.AddMinutes(1)||quote.At<lastBrokerTick)
   throw new ArgumentException("F3M_INVALID_BROKER_WALLET_QUOTE_CLOCK");
  bool hx=symbol=="XAUUSD"&&input.Xau.HasValue,he=symbol=="EURUSD"&&input.Eur.HasValue,
   hb=symbol=="BTCUSD"&&input.Btc.HasValue;
  if(!hx&&!he&&!hb)throw new ArgumentException("F3M_BROKER_WALLET_SYMBOL_NOT_OPEN");
  quote.Check(input.Minute,observed);
  try{
   SetClock(observed);
   SetBrokerQuote(symbol,quote);lastBrokerTick=quote.At;
   if(hb){host.Btc?.Manage(observed);RecordBtc();}
   ProcessWalletQuote(observed,hx,he,hb);
  }catch{lifecycle=Lifecycle.Faulted;throw;}
 }

 public void CloseBrokerMinute(DateTime certified){
  RequireBrokerShadow();
  if(brokerMinute is not F3mBrokerWalletOpening input||certified.Kind!=DateTimeKind.Utc
    ||certified<input.Minute.AddMinutes(1)||certified<_clock)
   throw new ArgumentException("F3M_INVALID_BROKER_WALLET_CLOSE");
  try{
   FinishWalletMinute(input.Minute,certified);
   brokerCertified=certified;
   brokerMinute=null;
  }catch{lifecycle=Lifecycle.Faulted;throw;}
 }

 internal (double Balance,double Equity,double Margin,int Orders,int Positions,int Closed) BrokerWalletSnapshot(){
  RequireBrokerShadow();
  return (host.Account.Balance,host.Account.Equity,host.Account.Margin,host.Requests,host.Positions.Count,host.History.Count);
 }
}

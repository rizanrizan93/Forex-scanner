# Account leverage vs broker margin — F3M106

Owner confirmed account nominal leverage 1:200 for all instruments. Read-only audit run 50653390768 (20 Dec 2026, 23:57 WIB) confirms `Account.PreciseLeverage=200` in the contract records; no account leverage change made.

| Symbol | Recorded account leverage | Long margin/notional ratio | Approx effective margin leverage | Minimum native units |
|---|---:|---:|---:|---:|
| EURUSD | 200 | 0.004996765695750406 | 200.13 | 1000 |
| XAUUSD | 200 | 0.005001216807807257 | 199.95 | 1 |
| BTCUSD | 200 | 0.019995435824431376 | 50.01 | 0.01 |

In RizanF3MediumRobot.cs, the contract ratio is calculated at startup as cTrader Symbol.GetEstimatedMargin(side, minVolume) divided by minVolume*Ask. It is not an artificial strategy leverage cap. The shadow model uses observed startup ratios; real BrokerOpen re-queries GetEstimatedMargin for the direction and proposed volume, enforces total projected account margin <= 50% of current actual equity, then requires Order Yes, fresh quote, valid volume/protection and funded state. Do not infer a fixed BTC broker margin at every future quote or tier. Dynamic changes in shadow ratios are not yet verified.

The primary rolling native control uses 200/200/50 effective approximation derived from broker measurements. Static observed contract control in 2026 preserves all order ledgers and balances. An all-200 static simulation would be a separate counterfactual, not actual broker qualification unless a new read-only margin quote supports it. No retuning, production code change, live order or journal change.

Official cTrader references: https://help.ctrader.com/trading-with-ctrader/conditions/ and https://help.ctrader.com/ctrader-algo/references/MarketData/Symbols/Symbol/DynamicLeverage/ .

# F4C physical prefix versus terminal receipt

I executed the seven existing fixtures and one additional fixture against the [pinned native-receipt book builder](https://github.com/rizanrizan93/Forex-scanner/blob/95b646e2f3667b82c9f262d0f59944102320e419/research/cp212_multi_expert/cp220/build_f4_cohort_book.py). It preserves prior marks when later realized P&L changes between two accepted full synthetic receipts. It rejects a physically truncated synthetic receipt if a position is genuinely open at the new cutoff, before it builds any marks. This fail-closed behavior is appropriate for a terminal financial receipt. It is **not** evidence of look-ahead or a historical failure; it is a limitation of reusing this strict terminal entry point as a harness for arbitrary physical-prefix tests.

For the historical gate: export observation-only checkpoints with exact open positions and account state, no artificial liquidation. Build marks through the decision clock from those reconciled events; keep terminal checks for financial qualification. At minimum separately compare physical-prefix histories on dates provably flat in both cost arms and perturb later raw prices. Slicing a full-run book checks selector clocks, not native evidence generation under a physical cut. Do not loosen the final receipt guard to make a prefix test pass.

Fixture (save the pinned builder as `source.py` alongside it):

```python
from copy import deepcopy
from datetime import datetime,timedelta,timezone
from source import marks,fmt
birth=datetime(2023,1,1,tzinfo=timezone.utc)
d=lambda n:birth+timedelta(days=n)
before=d(2)
entry=d(1)+timedelta(hours=23,minutes=45)
eq=d(2)-timedelta(minutes=5)
settle=d(3)+timedelta(hours=1)
base={"Summary":{"cfg":{"Cost":2,"Leverage":200,"Adverse":False},"ActualCutoff":fmt(d(5)),"TotalContributions":100,"OpenPositions":0,"TerminalForcedCloses":0,"ErrorCount":0,"AccountingBlock":False,"Quarantined":False,"EndingBalance":110},"CashFlows":[],"Open":[],"Errors":[],"Ledger":[{"Pnl":10}],"OrderLedger":[{"EntryTime":fmt(entry),"ClosingTime":fmt(settle),"NetProfit":10}],"CashLedger":[{"At":fmt(settle),"Balance":110}],"EquityCurve":[{"At":fmt(eq),"Equity":98}]}
a,_=marks(base,birth,100,2,d(5))
assert a[before]==98
different=deepcopy(base)
different["OrderLedger"][0]["NetProfit"]=-20
different["Ledger"][0]["Pnl"]=-20
different["Summary"]["EndingBalance"]=80
different["CashLedger"][0]["Balance"]=80
b,_=marks(different,birth,100,2,d(5))
assert {t:v for t,v in a.items() if t<=before}=={t:v for t,v in b.items() if t<=before}
assert a[d(4)]!=b[d(4)]
prefix=deepcopy(base)
prefix["Summary"].update(ActualCutoff=fmt(before),OpenPositions=1,EndingBalance=100)
prefix["Open"]=[{"EntryTime":fmt(entry)}]
prefix["OrderLedger"]=[]
prefix["Ledger"]=[]
prefix["CashLedger"]=[]
try:
    marks(prefix,birth,100,2,before)
except ValueError as e:
    assert str(e)=="invalid terminal"
else: raise AssertionError("open native prefix unexpectedly accepted")
print("PASS: accepted future PnL perturbation preserves prior marks; physical prefix with genuinely open position fails closed")
```

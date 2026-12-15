"""Research-only CP217A: causal paired native evidence scoring and intent arbitration.
No trading side effects. Diagnostic portfolio paths cannot authorize orders.
"""
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import isfinite, log1p, sqrt, fsum

@dataclass(frozen=True)
class Pair:
    expert: str
    contract: str
    symbol: str
    side: str
    signal: datetime
    known: datetime
    wallet_n: float
    wallet_s: float
    normal: float
    stress: float
    independent: bool
    def __post_init__(self):
        assert self.expert and self.contract and self.symbol and self.side in ('Buy','Sell')
        assert self.signal.tzinfo is not None and self.known.tzinfo is not None and self.signal < self.known
        assert all(isfinite(v) for v in (self.wallet_n,self.wallet_s,self.normal,self.stress))
        assert min(self.wallet_n,self.wallet_s)>0 and min(self.normal,self.stress)>-1
    @property
    def key(self): return (self.expert,self.contract,self.symbol,self.side,self.signal)

@dataclass(frozen=True)
class Intent:
    expert: str
    contract: str
    symbol: str
    side: str
    at: datetime
    wallet: float
    margin_after: float  # conservative post-fill margin / equity, including reservations
    loss_budget_after: float  # conservative stressed portfolio loss / equity
    minimum_lot_feasible: bool
    incumbent: bool=False
    def feasible(self):
        return (self.wallet>0 and isfinite(self.wallet) and self.at.tzinfo is not None
                and self.minimum_lot_feasible and isfinite(self.margin_after) and isfinite(self.loss_budget_after)
                and 0<=self.margin_after<=.5 and 0<=self.loss_budget_after<.6)

class Book:
    def __init__(self, rows):
        self.rows=tuple(rows); keys=[r.key for r in self.rows]
        if len(set(keys))!=len(keys): raise ValueError('duplicate pair identity')
    def score(self, i, diagnostic=False):
        if not i.feasible(): return 'INFEASIBLE',0,None
        a=[r for r in self.rows if (r.expert,r.contract,r.symbol,r.side)==(i.expert,i.contract,i.symbol,i.side)
           and (diagnostic or r.independent) and i.at-timedelta(days=730)<=r.known<i.at
           and .5*i.wallet<=r.wallet_n<=2*i.wallet and .5*i.wallet<=r.wallet_s<=2*i.wallet]
        a=sorted(a,key=lambda r:(r.known,r.signal))[-32:]; n=len(a)
        if n<8:return 'UNKNOWN',n,None
        def bounds(k):
            v=[log1p(getattr(r,k)) for r in a]; m=fsum(v)/n
            se=sqrt(fsum((x-m)**2 for x in v)/(n-1)/n)
            return m-se,m+se
        nlo,nhi=bounds('normal'); slo,shi=bounds('stress')
        score=min(nlo,slo)
        return ('QUALIFIED' if score>0 else 'NEGATIVE' if max(nhi,shi)<0 else 'UNCERTAIN',n,score)
    def choose(self, intents):
        # Only one idle-slot award. This does not execute or reserve any orders.
        # An existing open basket remains owned by its original native contract outside this function.
        intents=tuple(intents)
        if not intents:return None
        if len({i.at for i in intents})!=1: raise ValueError('mixed decision clocks')
        if sum(i.incumbent for i in intents)>1: raise ValueError('multiple incumbent intents')
        scored=[(i,self.score(i)) for i in intents]
        qualified=[(i,s[2]) for i,s in scored if s[0]=='QUALIFIED']
        if qualified:return sorted(qualified,key=lambda x:(-x[1],not x[0].incumbent,x[0].expert,x[0].contract,x[0].symbol,x[0].side))[0][0]
        return next((i for i,s in scored if i.incumbent and s[0] in ('UNKNOWN','UNCERTAIN')),None)

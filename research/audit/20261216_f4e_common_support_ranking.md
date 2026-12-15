# F4E candidate ranking: common within pair is not common across pairs

Pinned [F4E source](https://github.com/rizanrizan93/Forex-scanner/blob/95b646e2f3667b82c9f262d0f59944102320e419/research/cp212_multi_expert/cp220/apply_cp220f4e_cross_wallet.py) (commit 95b646e2f3667b82c9f262d0f59944102320e419, `research/cp212_multi_expert/cp220/apply_cp220f4e_cross_wallet.py`). `CrossWalletBest` intersects dates within each incumbent/challenger pair, chooses the nearest wallet-scale pair without using returns, and ranks challengers by the minimum paired improvement. When there are two challengers, their scores can use distinct end dates and optional horizons. Each date can be strictly prior, and yet the innovations measured need not be comparable. This does not show look-ahead or affect F4B's verified 2023 results.

Synthetic fixture: flat incumbent, equal cost-arm series for clarity, both challengers eligible and above 0.025, no drawdown. X ends three days earlier than M, still within four-day freshness. The choice is M on pair-specific histories but X on common history. Common support is a sensitivity check, not proof that X is better: it excludes recent evidence for M. If fewer than two alternatives qualify, preserve the existing pairwise test without comparing unmatched scores. Candidate experiment: collect same-clock end day, selected anchor tuple, availability latency and paired separation for each option; if multiple options compete, compare only when synchronized coverage exists, otherwise abstain as a separate one-factor arm. Report decision divergence/frequency as well as paired P&L before expanding; no historical cause inferred.

```json
{
  "independent": {
    "X": {
      "end": 96,
      "increment": 0.1680000000000002
    },
    "M": {
      "end": 99,
      "increment": 0.42566666666666664
    }
  },
  "synchronized": {
    "X": {
      "end": 96,
      "increment": 0.1680000000000002
    },
    "M": {
      "end": 96,
      "increment": 0.08399999999999977
    }
  }
}
```

```javascript
// Synthetic mirror of the F4E cross-pair ranking boundary.
const now=100,wallet=100;
const dates=Array.from({length:100},(_,i)=>i);
const series=(d,rate,jump=0)=>Object.fromEntries(d.map(i=>[i,100*Math.exp(rate*i+(i>=98?jump:0))]));
const I=series(dates,0),X=series(dates.filter(i=>i<=96),.006),M=series(dates,.003,.25);
function audit(challenger,commonDates=null){
 const d=(commonDates??dates).filter(i=>i<now&&i>=now-100&&I[i]&&challenger[i]);
 if(d.length<11||d.at(-1)<now-4) throw Error("insufficient history");
 const e=d.at(-1);
 const anchor=(days,n,tol)=>{
  const k=d.findLastIndex(i=>i<=e-days);return k>=0&&d[k]>=e-days-tol&&d.length-1-k>=n?d[k]:null;
 };
 const f=anchor(14,10,4);
 if(f==null)throw Error("no fast anchor");
 if(challenger[f]<wallet*.25||challenger[f]>wallet*4)throw Error("no matching capital");
 const horizons=[[f,.5],[anchor(28,20,7),.3],[anchor(84,60,9),.2]].filter(([a])=>a!=null);
 // Flat incumbent and identical cost arms here: increment equals paired minimum.
 return {end:e,increment:horizons.reduce((s,[a,w])=>s+w*28/(e-a)*Math.log(challenger[e]/challenger[a]),0)/horizons.reduce((s,[a,w])=>s+w,0)};
}
const independent={X:audit(X),M:audit(M)};
const common=dates.filter(i=>I[i]&&X[i]&&M[i]);
const synchronized={X:audit(X,common),M:audit(M,common)};
if(independent.X.end!==96||independent.M.end!==99||independent.M.increment<=independent.X.increment||
 synchronized.X.end!==synchronized.M.end||synchronized.X.increment<=synchronized.M.increment||
 Object.values({...independent,...synchronized}).some(s=>s.increment<=.025))throw Error("fixture failed");
console.log(JSON.stringify({independent,synchronized},null,2));
```

No native replay or live change. The official F4C branch already contains 36 donor arms and 2023 historical adaptive results. Do not repeat those merely to restore context; preserve F4B and complete the missing F4A+B stress arm and 2024 challenger before comparing F4E.

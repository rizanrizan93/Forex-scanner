# CP220F3: matched-wallet paired cohort fixture

Pinned comparison: F3 research branch head `676e64911b07c46813301768983cf922c130f196`, scorer `Cp220GrowthSelector.cs` plus F2 all-scale and F3 BTC readiness patches. The actual F3 standalone shadow replay pair qualifies at a given anchor only if the live replay wallet is in [max(normal, stress)/4, 4×min(normal, stress)]. If the two anchors differ by more than 16×, the interval is empty. This is a structural condition, not a measured historical rejection frequency.

Tested one **diagnostic alternative**: allow a previously registered, independently replayed paired wallet cohort of the same donor. Select the pair nearest the decision wallet at the common anchor by worst log-distance across costs. Do not use performance to pick a cohort or combine cost arms from separate cohorts; only after matching do we calculate paired returns. Require common anchor/endpoint, strictly prior availability, and retain the M admission rule. Fixture result (10 synthetic checks):

```json
{
  "tests": 10,
  "checks": [
    "Original anchor with empty interval is ineligible",
    "Registered comparable cohort restores a paired X score",
    "Farther cohort with much higher return is not selected",
    "The normal and stress arms cannot be taken from different cohorts",
    "Same-clock availability remains ineligible",
    "Different endpoint is not comparable",
    "Late registration is not eligible",
    "M5 readiness still gates new entry but does not force active M out",
    "Duplicate identities or extra copies cannot multiply evidence",
    "Lexical tie is stable under input order and ignores returns"
  ]
}
```

This tests the matching rule only, not the native C# selector or a financial replay. It does not remove F3's readiness/coverage issue, estimate P&L or assert that wallet matching explains the historical regressions. A valid historical comparison would require pre-registering cohort creation/capital and common warmup, independent native order/position state with the same broker constraints, immutable paired receipts, independently verified per-mark availability, effect on F3's 14/28/84-day common support, and exact baseline Missing reconciliation. Score on the same common horizon set across eligible donors; do not use multiple replicas as independent signal votes. Start by diagnosing already-run 2014/2023 histories rather than rerunning baseline or tuning parameters on their final balances. Isolate the cohort change from any persistence or seed ablation. No strategy parameters, frozen branches or live execution were changed.

## Reproduce
Save as `cp220f3_wallet_cohort_fixture.mjs` and run with Node.

```js
// CP220F3 wallet-cohort comparator, synthetic research fixture only.
// Run: node cp220f3_wallet_cohort_fixture.mjs
import assert from 'node:assert/strict';
const ids = ['I','X','M'];
const points = (v) => Number.isFinite(v) && v > 0;
function draw(rows, {wallet, now, fast, end, btcReady, active}) {
  if (!points(wallet) || ![now,fast,end].every(Number.isFinite) || !(fast < end && end < now)) return {};
  const chosen = {};
  const seen=new Set();
  for (const r of rows) {
    const key=r.mode+':'+r.cohort;
    if (seen.has(key)) throw Error('duplicate cohort');
    seen.add(key);
    if (!ids.includes(r.mode) || (r.mode==='M' && !btcReady && active!=='M')) continue;
    const a=r.fast, z=r.end;
    // Cohorts and configuration must be registered before the anchor.
    if (!(r.registered < fast) || !(a.at===fast && z.at===end) || ![a.known,z.known].every(Number.isFinite) ||
        a.known<a.at || z.known<z.at || a.known>=now || z.known>=now || ![a.n,a.s,z.n,z.s].every(points)) continue;
    if ([a.n,a.s].some(v=>v<wallet/4 || v>wallet*4)) continue;
    const distance=Math.max(Math.abs(Math.log(a.n/wallet)),Math.abs(Math.log(a.s/wallet)));
    const old=chosen[r.mode];
    // Selection uses anchor scale, not return. Lexical ID is a fixed tie break.
    if (!old || distance<old.distance || (distance===old.distance && r.cohort<old.r.cohort)) chosen[r.mode]={r,distance};
  }
  return Object.fromEntries(Object.entries(chosen).map(([mode,{r}])=>[
    mode,{cohort:r.cohort,n:Math.log(r.end.n/r.fast.n),s:Math.log(r.end.s/r.fast.s)}
  ]));
}
const query={wallet:100,now:100,fast:85,end:99,btcReady:true,active:'I'};
const row=(mode,cohort,n,s,zN,zS)=>({mode,cohort,registered:60,fast:{at:85,known:86,n,s},end:{at:99,known:99,n:zN,s:zS}});
const i=row('I','fixed',100,100,101,101);
const x=row('X','original',1700,100,5000,110);
const x2=row('X','small',100,95,107,102);
const x3=row('X','large',210,210,100000,100000);
const m=row('M','valid',96,110,100,105);
const checks=[];
function check(name,fn){fn();checks.push(name);}
check('Original anchor with empty interval is ineligible',()=>assert.equal(draw([i,x],query).X,undefined));
check('Registered comparable cohort restores a paired X score',()=>assert.equal(draw([i,x,x2],query).X.cohort,'small'));
check('Farther cohort with much higher return is not selected',()=>assert.equal(draw([x2,x3,i],query).X.cohort,'small'));
check('The normal and stress arms cannot be taken from different cohorts',()=>{
  assert.equal(draw([i,row('X','normalOnly',100,1700,105,1800),row('X','stressOnly',1700,100,1800,105)],query).X,undefined);
});
check('Same-clock availability remains ineligible',()=>assert.deepEqual(draw([i,{...x2,end:{...x2.end,known:100}}],query),draw([i],query)));
check('Different endpoint is not comparable',()=>assert.equal(draw([i,{...x2,end:{...x2.end,at:98}}],query).X,undefined));
check('Late registration is not eligible',()=>assert.equal(draw([i,{...x2,registered:85}],query).X,undefined));
check('M5 readiness still gates new entry but does not force active M out',()=>{assert.equal(draw([i,m],{...query,btcReady:false}).M,undefined);assert.equal(draw([i,m],{...query,btcReady:false,active:'M'}).M.cohort,'valid');});
check('Duplicate identities or extra copies cannot multiply evidence',()=>assert.throws(()=>draw([x2,x2],query),/duplicate/));
check('Lexical tie is stable under input order and ignores returns',()=>{let alt={...x2,cohort:'a',end:{...x2.end,n:52}};assert.equal(draw([x2,alt],query).X.cohort,'a');assert.deepEqual(draw([x2,alt],query),draw([alt,x2],query));});
console.log(JSON.stringify({tests:checks.length,checks},null,2));
```

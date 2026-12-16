# F4G: distinguish cold-start from missing 28-day evidence

The [pinned F4G source](https://github.com/rizanrizan93/Forex-scanner/blob/c3df05c4aea5aafbe2689515820c3556be3bc5f9/research/cp212_multi_expert/cp220/apply_cp220f4g_horizon_confirm.py) permits the legacy route when both donor scores have no mid anchor. It correctly preserves true cold starts by design. But rolling evidence gaps can also make that anchor unavailable even with an unchanged fast anchor, endpoint and current wallet. This difference can matter when reviewing the historical challenger, without implying a leak.

A synthetic two-cost score fixture removes a single prior mark on day 71. The mid confirmation goes from veto to bypass (no eligible 28-day anchor); both fast inputs are unchanged and F4E permits both versions. This is an isolated **single-clock eligibility** result: it does not imply two confirmations actually occurred or a historical trade changed.

```json
{
  "full": {
    "fast": 85,
    "mid": 71,
    "e": 99,
    "fastGrowth": 0.3646431135879092,
    "midGrowth": -0.016129381929883755,
    "aggregate": 0.22185342776873682,
    "f4eAllows": true,
    "f4gAllows": false
  },
  "removed": 71,
  "drop": {
    "fast": 85,
    "mid": null,
    "e": 99,
    "fastGrowth": 0.3646431135879092,
    "midGrowth": null,
    "aggregate": 0.3646431135879092,
    "f4eAllows": true,
    "f4gAllows": true
  }
}
```

Log separate outcomes for insufficient duration, missing 28-day anchor after the donor pair has previously had one, and mid disagreement. Investigate whether actual 2025 or 2024 divergence falls in that second group before testing any policy change. Preserve exact disabled-control parity and isolate F4G from F4F. No financial replay, no live changes.

```javascript
const at=100;
const days=Array.from({length:29},(_,i)=>71+i);
function calculate(dates){
 const common=dates.filter(d=>d<at&&d>=at-100),e=common.at(-1);
 function anchor(L,N,wiggle){
  const b=common.findLastIndex(d=>d<=e-L);
  return b>=0&&common[b]>=e-L-wiggle&&common.length-1-b>=N?common[b]:null;
 }
 const fast=anchor(14,10,4),mid=anchor(28,20,7);
 // Identical cost arms here, active flat at $100, challenger
 // declines gradually to $82 and then rebounds to $98.40.
 const value=d=>d<=85?100*Math.exp(Math.log(.82)*(d-71)/14):82*Math.exp(Math.log(1.2)*(d-85)/14);
 const growth=d=>28/(e-d)*Math.log(value(e)/value(d));
 const fastGrowth=growth(fast),midGrowth=mid===null?null:growth(mid);
 const aggregate=mid===null?fastGrowth:(.5*fastGrowth+.3*midGrowth)/.8;
 const f4eAllows=fastGrowth>0&&aggregate>.025&&value(fast)>=25&&value(fast)<=400;
 const f4gAllows=f4eAllows&&(midGrowth===null||midGrowth>0);
 return {fast,mid,e,fastGrowth,midGrowth,aggregate,f4eAllows,f4gAllows};
}
const full=calculate(days),drop=calculate(days.filter(d=>d!==71));
if(full.fast!==drop.fast||full.e!==drop.e||full.mid!==71||drop.mid!==null||
 !full.f4eAllows||!drop.f4eAllows||full.f4gAllows||!drop.f4gAllows)
 throw Error("fixture failed");
console.log(JSON.stringify({full,removed:71,drop},null,2));
```

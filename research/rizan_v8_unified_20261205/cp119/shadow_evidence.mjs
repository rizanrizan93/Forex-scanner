// CP119 standalone research prototype — NO order authority; not native replay.
// Input returns: matched counterfactual baskets, same fixed ex-ante reference capital,
// net of modeled costs 1x/2x; knownAt is publication/availability time, not just close.
// Caller MUST supply causal entry-time regime and independently matched shadow observations.
// z/min/max are provisional; iid SE is descriptive, not a calibrated confidence guarantee.
// No automatic veto, sizing or incumbent replacement. No live deployment.
function evaluate(events, query, options={}) {
  const min=options.minSamples??16, max=options.maxSamples??32, z=options.z??1.645;
  if(!Number.isInteger(min)||!Number.isInteger(max)||min<2||max<min||!Number.isFinite(z)||z<0)throw Error("bad options");
  const keys=["symbol","strategy","side","regime"];
  if(!["BUY","SELL"].includes(query.side)||!Number.isFinite(query.at)||keys.some(k=>typeof query[k]!=="string"||!query[k]))throw Error("bad query");
  const eligible=events.filter(e=>Number.isFinite(e.knownAt)&&e.knownAt<query.at && keys.every(k=>e[k]===query[k]));
  const ids=new Set();
  for(const e of eligible){
    if(typeof e.id!=="string"||!e.id||ids.has(e.id))throw Error("duplicate or absent observation id");
    ids.add(e.id);
    if(!Number.isFinite(e.entryAt)||!Number.isFinite(e.closeAt)||e.entryAt>=e.closeAt||e.closeAt>e.knownAt)throw Error("invalid event chronology");
    if(![e.normal,e.stress].every(v=>Number.isFinite(v)&&v>-1))throw Error("invalid normalized return");
    if(e.stress>e.normal)throw Error("unpaired or inconsistent cost observation");
  }
  const window=eligible.sort((a,b)=>a.knownAt-b.knownAt||a.closeAt-b.closeAt||(a.id<b.id?-1:a.id>b.id?1:0)).slice(-max);
  const n=window.length;
  if(n<min)return {status:"INSUFFICIENT_EVIDENCE",n,score:null};
  function stats(key){
    const a=window.map(e=>Math.log1p(e[key]));
    const mean=a.reduce((s,x)=>s+x,0)/n;
    const se=Math.sqrt(a.reduce((s,x)=>s+(x-mean)**2,0)/(n-1)/n);
    return {mean,se,lower:mean-z*se,upper:mean+z*se};
  }
  const normal=stats("normal"),stress=stats("stress");
  const status=normal.lower>0&&stress.lower>0?"POSITIVE_SHADOW_EVIDENCE":normal.upper<0&&stress.upper<0?"NEGATIVE_SHADOW_EVIDENCE":"MIXED_OR_UNCERTAIN";
  return {status,n,score:Math.min(normal.lower,stress.lower),normal,stress};
}
function selfTest(){
  const tests=[];function check(name,v){if(!v)throw Error(name);tests.push(name)}
  const q={symbol:"XAUUSD",strategy:"fixture",side:"BUY",regime:"BULL",at:100};
  const rows=Array.from({length:20},(_,i)=>({id:"b"+i,symbol:q.symbol,strategy:q.strategy,side:q.side,regime:q.regime,entryAt:i,closeAt:i+1,knownAt:i+2,normal:.02,stress:.01}));
  const base=evaluate(rows,q);
  check("positive BUY",base.status==="POSITIVE_SHADOW_EVIDENCE");
  const sell=rows.map(e=>({...e,id:"s"+e.id,side:"SELL",regime:"BEAR"}));
  check("positive SELL",evaluate(sell,{...q,side:"SELL",regime:"BEAR"}).status==="POSITIVE_SHADOW_EVIDENCE");
  check("regime isolation",evaluate(rows,{...q,regime:"BEAR"}).status==="INSUFFICIENT_EVIDENCE");
  check("symbol isolation",evaluate(rows,{...q,symbol:"EURUSD"}).status==="INSUFFICIENT_EVIDENCE");
  check("strategy isolation",evaluate(rows,{...q,strategy:"other"}).status==="INSUFFICIENT_EVIDENCE");
  check("side isolation",evaluate(rows,{...q,side:"SELL"}).status==="INSUFFICIENT_EVIDENCE");
  const future={...rows[0],id:"future",entryAt:99,closeAt:100,knownAt:101,normal:-.9,stress:-.95};
  const equal={...future,id:"equal",entryAt:98,closeAt:99,knownAt:100};
  check("future perturbation",JSON.stringify(evaluate([...rows,future],q))===JSON.stringify(base));
  check("same-time close excluded",JSON.stringify(evaluate([...rows,equal],q))===JSON.stringify(base));
  check("physical prefix equivalence",JSON.stringify(evaluate([...rows,future,equal],q))===JSON.stringify(evaluate(rows.filter(e=>e.knownAt<q.at),q)));
  check("ordering invariance",JSON.stringify(evaluate([...rows].reverse(),q))===JSON.stringify(base));
  check("stress deterioration",evaluate(rows.map(e=>({...e,stress:-.01})),q).status==="MIXED_OR_UNCERTAIN");
  check("negative both costs",evaluate(rows.map(e=>({...e,normal:-.01,stress:-.02})),q).status==="NEGATIVE_SHADOW_EVIDENCE");
  check("cold start",evaluate(rows.slice(0,15),q).status==="INSUFFICIENT_EVIDENCE");
  check("window bounds",evaluate([...rows,...rows.map((e,i)=>({...e,id:"extra"+i,entryAt:i+30,closeAt:i+31,knownAt:i+32}))],q).n===32);
  let failed=false;try{evaluate([...rows,rows[0]],q)}catch{failed=true}check("duplicate rejection",failed);
  failed=false;try{evaluate([{...rows[0],closeAt:50},...rows.slice(1)],q)}catch{failed=true}check("chronology rejection",failed);
  failed=false;try{evaluate([{...rows[0],stress:.5},...rows.slice(1)],q)}catch{failed=true}check("cost consistency rejection",failed);
  return tests;
}
export {evaluate,selfTest};

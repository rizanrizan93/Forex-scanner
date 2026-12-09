import assert from 'node:assert/strict';
import * as baseline from './persistent_affordable_selector.mjs';
import * as challenger from './shared_window_challenger.mjs';
const a={id:'incumbent',configHash:'a',symbol:'XAUUSD',side:'BUY',signalKnownAt:1,signalActive:true,brokerFeasible:true,ownershipFeasible:true};
const b={...a,id:'fast-buy',configHash:'b'};
const c={...a,id:'bear-sell',configHash:'c',side:'SELL'};
const key=i=>JSON.stringify([i.id,i.configHash,i.symbol,i.side]);
const ev=(i,start,normal,width=5,count=16,increment=10)=>Array.from({length:count},(_,k)=>({id:i.id,configHash:i.configHash,symbol:i.symbol,side:i.side,context:'one',start:start+k*increment,end:start+k*increment+width,knownAt:start+k*increment+width+1,normalLog:normal,stressLog:normal-.0003}));
const fixture={at:1000,context:'one',intents:[a,b,c],confirmations:1};
const run=(mod,q)=>mod.choosePersistent({...fixture,...q});
const checks=[
 {name:'no incumbent, disjoint evidence',q:{state:{},intents:[b,c],observations:[...ev(b,10,.04),...ev(c,500,.005)]},before:'fast-buy',after:null},
 {name:'unaffordable incumbent, disjoint evidence',q:{state:{incumbent:key(a)},intents:[{...a,brokerFeasible:false},b,c],observations:[...ev(a,10,.01),...ev(b,10,.04),...ev(c,500,.005)]},before:'fast-buy',after:null},
 {name:'eligible incumbent, challengers matched against different periods',q:{state:{incumbent:key(a)},observations:[...ev(a,10,.01),...ev(a,500,.01),...ev(b,10,.04),...ev(c,500,.005)]},before:'fast-buy',after:'incumbent'},
 {name:'same start/end pairs but unequal durations between periods',q:{state:{incumbent:key(a)},intents:[a,b],observations:[...ev(a,10,.01,5,8),...ev(a,500,.01,50,8,60),...ev(b,10,.04,5,8),...ev(b,500,.04,50,8,60)]},before:'fast-buy',after:'incumbent'},
 {name:'same evidence intervals rank valid positive alternative',q:{state:{},intents:[b,c],observations:[...ev(b,10,.04),...ev(c,10,.005)]},before:'fast-buy',after:'fast-buy'},
 {name:'single feasible alternative with same-size windows remains eligible',q:{state:{incumbent:key(a)},intents:[{...a,brokerFeasible:false},b],observations:[...ev(b,10,.04)]},before:'fast-buy',after:'fast-buy'},
];
const outputs=checks.map(({name,q,before,after})=>{
 const x=run(baseline,q), y=run(challenger,q);
 assert.equal(x.selected?.id??null,before,name);assert.equal(y.selected?.id??null,after,name);
 return {name,baseline:{selected:before,reason:x.reason},challenger:{selected:after,reason:y.reason}};
});
const btests=baseline.selfTest(),ctests=challenger.selfTest();
assert.equal(btests.length,18);assert.deepEqual(ctests,btests);
console.log(JSON.stringify({baseline_upstream_tests:btests.length,challenger_upstream_tests:ctests.length,fixture_cases:outputs},null,2));

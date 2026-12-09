// Audit challenger: apply one shared cohort and equal-duration witness; offline only.
// CP129B research-only selector. Fixture tests, no native adapter or order execution.
// Inputs: equal-duration, nonoverlapping, paired wallet-aware shadow windows, including idle periods.
// One competition scope per state. Broker feasibility and ownership must be computed by native authority; no reservation here.
// Defaults provisional, not fitted. Normal growth objective; stress is report/tiebreak only.
function choosePersistent(q){
  const {at,context,intents,observations,state={},coldStart=[],minWindows=16,maxWindows=32,confirmations=4,minAdvantage=0.001}=q;
  if(!Number.isFinite(at)||typeof context!=="string"||!context||!Number.isInteger(minWindows)||minWindows<2||!Number.isInteger(maxWindows)||maxWindows<minWindows||!Number.isInteger(confirmations)||confirmations<1||!Number.isFinite(minAdvantage)||minAdvantage<0)throw Error("invalid selector policy");
  if(state.at!==undefined&&at<state.at)throw Error("nonmonotonic clock");
  const key=i=>JSON.stringify([i.id,i.configHash,i.symbol,i.side]);
  const ids=new Set();
  const eligible=intents.filter(i=>{
    if(typeof i.id!=="string"||!i.id||!i.configHash||!["XAUUSD","EURUSD","BTCUSD"].includes(i.symbol)||!["BUY","SELL"].includes(i.side)||!Number.isFinite(i.signalKnownAt))throw Error("invalid contract intent");
    const k=key(i);if(ids.has(k))throw Error("duplicate intent");ids.add(k);
    return i.signalKnownAt<at&&i.signalActive===true&&i.brokerFeasible===true&&i.ownershipFeasible===true;
  });
  const cache=new Map();
  function rows(i){
    const k=key(i);if(cache.has(k))return cache.get(k);
    const r=observations.filter(o=>o.knownAt<at&&o.context===context&&key(o)===k).sort((a,b)=>a.end-b.end||a.start-b.start);
    let last=-Infinity;for(const o of r){if(![o.start,o.end,o.knownAt,o.normalLog,o.stressLog].every(Number.isFinite)||o.start>=o.end||o.end>o.knownAt||o.start<last)throw Error("invalid evidence");last=o.end;}
    const used=r.slice(-maxWindows);cache.set(k,used);return used;
  }
  const mean=(r,k)=>r.reduce((s,o)=>s+o[k],0)/r.length;
  const incumbent=eligible.find(i=>key(i)===state.incumbent);
  const cohort=eligible.filter(i=>i!==incumbent&&rows(i).length>=minWindows);
  const ranked=incumbent?[incumbent,...cohort]:cohort;
  // Missing observations are not idle-wallet zero returns. All ranked contracts
  // must share the same windows. The native producer must emit completed idle windows.
  const stamp=o=>`${o.start}:${o.end}`;
  const index=new Map(ranked.map(i=>[key(i),new Map(rows(i).map(o=>[stamp(o),o]))]));
  const shared=ranked.length?rows(ranked[0]).filter(o=>ranked.every(i=>index.get(key(i)).has(stamp(o)))):[];
  const duration=shared[0]&&(shared[0].end-shared[0].start);
  const comparable=shared.length>=minWindows&&shared.every(o=>(o.end-o.start)===duration);
  const paired=i=>shared.map(o=>index.get(key(i)).get(stamp(o)));
  const base=comparable&&incumbent?mean(paired(incumbent),"normalLog"):0;
  const candidates=(comparable?cohort:[]).map(i=>{
    const matched=paired(i),last=matched[matched.length-1];
    const normal=mean(matched,"normalLog");
    return {i,s:{normal,stress:mean(matched,"stressLog"),advantage:normal-base,n:matched.length,stamp:stamp(last),end:last.end}};
  }).filter(x=>x.s.normal>0&&x.s.advantage>minAdvantage).sort((a,b)=>b.s.advantage-a.s.advantage||b.s.stress-a.s.stress||(key(a.i)<key(b.i)?-1:key(a.i)>key(b.i)?1:0));
  const next={at,incumbent:state.incumbent??null,pending:null};
  const emit=(i,reason,evidence=null)=>({selected:i?{id:i.id,configHash:i.configHash,symbol:i.symbol,side:i.side}:null,reason,evidence,state:next,eligibleCount:eligible.length});
  if(incumbent){
    if(candidates.length){
      const {i,s}=candidates[0],k=key(i),old=state.pending;
      const same=old&&old.key===k&&old.context===context;
      const count=same?old.count+(s.end>old.end?1:0):1;
      next.pending={key:k,context,count,end:same?Math.max(old.end,s.end):s.end};
      if(count>=confirmations){next.incumbent=k;next.pending=null;return emit(i,"PERSISTENT_UPGRADE",s);}
    }
    const r=rows(incumbent);
    if(r.length>=minWindows&&mean(r,"normalLog")<=0){
      // Positive replacement still needs persistence; do not force a losing trade.
      return emit(null,"INCUMBENT_NONPOSITIVE_WAIT");
    }
    return emit(incumbent,"RETAIN_PRODUCTIVE_INCUMBENT");
  }
  if(candidates.length){const {i,s}=candidates[0];if(!next.incumbent)next.incumbent=key(i);return emit(i,"AFFORDABLE_EVIDENCED_ALTERNATIVE",s);}
  // A predeclared cold-start order is a research prior, not a return estimate.
  // It may not override matured nonpositive evidence.
  const fallback=coldStart.map(k=>eligible.find(i=>key(i)===k)).find(i=>i&&rows(i).length<minWindows);
  if(fallback){if(!next.incumbent)next.incumbent=key(fallback);return emit(fallback,"COLD_START_PREDECLARED");}
  return emit(null,"NO_FEASIBLE_EVIDENCED_INTENT");
}
function selfTest(){
 const a={id:"static-xau",configHash:"a",symbol:"XAUUSD",side:"BUY",signalKnownAt:1,signalActive:true,brokerFeasible:true,ownershipFeasible:true};
 const b={...a,id:"bear-xau",configHash:"b",side:"SELL"};
 const c={...a,id:"btc",configHash:"c",symbol:"BTCUSD"};
 const key=i=>JSON.stringify([i.id,i.configHash,i.symbol,i.side]);
 const evidence=(i,n,s,count=20,ctx="trend")=>Array.from({length:count},(_,k)=>({...i,context:ctx,start:k*10,end:k*10+5,knownAt:k*10+6,normalLog:n,stressLog:s}));
 const q={at:200,context:"trend",intents:[a,b,c],observations:[...evidence(a,.01,.005),...evidence(b,.03,-.005),...evidence(c,.02,.01)],state:{incumbent:key(a)},coldStart:[key(a),key(b),key(c)],minWindows:16,confirmations:4};
 let checks=[];
 function t(name,fn){if(!fn())throw Error(name);checks.push(name);}
 let out=choosePersistent(q);
 t("profitable incumbent retained on one observation update",()=>out.selected.id===a.id&&out.state.pending.count===1);
 let same=choosePersistent({...q,at:201,state:out.state});
 t("repeated evaluation of same evidence does not count as persistence",()=>same.state.pending.count===1);
 let u=same;
 for(let k=21;k<=23;k++){u=choosePersistent({...q,at:k*10,state:u.state,observations:[...evidence(a,.01,.005,k),...evidence(b,.03,-.005,k),...evidence(c,.02,.01,k)]});}
 t("four matured updates allow upgrade without hard stress veto",()=>u.selected.id===b.id&&u.reason==="PERSISTENT_UPGRADE");
 const alt=choosePersistent({...q,intents:[{...a,brokerFeasible:false},b,c]});
 t("minimum-lot blocked incumbent cannot suppress affordable challenger",()=>alt.selected.id===b.id&&alt.state.incumbent===key(a));
 t("temporary alternate does not permanently retire incumbent",()=>choosePersistent({...q,at:201,state:alt.state}).selected.id===a.id);
 t("no feasible entry returns no trade",()=>choosePersistent({...q,intents:[a,b,c].map(i=>({...i,brokerFeasible:false}))}).selected===null);
 t("future signal ignored",()=>choosePersistent({...q,intents:[{...a,signalKnownAt:201},b,c]}).selected.id===b.id);
 t("future evidence perturbation unchanged",()=>JSON.stringify(choosePersistent({...q,observations:[...q.observations,{...b,context:"trend",start:200,end:205,knownAt:206,normalLog:100,stressLog:100}]}))===JSON.stringify(out));
 t("prefix equivalence",()=>JSON.stringify(choosePersistent({...q,observations:q.observations.filter(o=>o.knownAt<q.at)}))===JSON.stringify(out));
 t("regime change resets challenge persistence",()=>choosePersistent({...q,context:"range",state:out.state,observations:[...evidence(a,.01,.01,20,"range"),...evidence(b,.03,.02,20,"range")]}).state.pending.count===1);
 t("changed config has no inherited evidence",()=>choosePersistent({...q,intents:[a,{...b,configHash:"new"},c]}).state.pending.key===key(c));
 t("cold start uses explicit prior",()=>choosePersistent({...q,state:{},observations:[]}).selected.id===a.id);
 t("no forced trade on matured negative evidence",()=>choosePersistent({...q,observations:[...evidence(a,-.01,-.02),...evidence(b,-.03,-.03),...evidence(c,-.02,-.02)]}).selected===null);
 t("ownership conflict cannot be bypassed",()=>choosePersistent({...q,intents:[{...a,ownershipFeasible:false},b,c]}).selected.id===b.id);
 t("input permutation invariant",()=>JSON.stringify(choosePersistent({...q,intents:[c,b,a],observations:[...q.observations].reverse()}))===JSON.stringify(out));
 t("overlap detected",()=>{try{choosePersistent({...q,observations:[...q.observations,{...q.observations[0],start:1,end:4}]});return false}catch(e){return true}});
 t("monotonic time",()=>{try{choosePersistent({...q,state:{...q.state,at:201}});return false}catch(e){return true}});
 t("reverse selection on sustained changed evidence",()=>{let x={incumbent:key(b)};for(let k=20;k<=23;k++){let z=choosePersistent({...q,at:k*10,state:x,observations:[...evidence(a,.04,.02,k),...evidence(b,.01,.005,k),...evidence(c,.005,.001,k)]});x=z.state;if(k===23)return z.selected.id===a.id;}return false});
 return checks;
}
export {choosePersistent,selfTest};

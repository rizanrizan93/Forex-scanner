// CP120A research-only immutable strategy selection. Never send orders.
// Context and risk-admission stamps must be computed causally by upstream engine.
// Equal-duration matched windows, net log returns under independently simulated costs.
// Thresholds provisional; no native integration or financial performance claim.
function chooseStrategy({at,context,incumbent,intents,observations,minWindows=16,maxWindows=32}) {
  // Research selector only. No mutation, position sizing or execution authority.
  if(!Number.isFinite(at)||!Number.isInteger(minWindows)||!Number.isInteger(maxWindows)||minWindows<2||maxWindows<minWindows) throw Error("invalid time or windows");
  if(typeof context!=="string"||!context) throw Error("missing causal context");
  const keys=new Set();
  const available=intents.filter(i=>{
    if(!i.id||!i.configHash||keys.has(i.id)) throw Error("duplicate or invalid strategy identity");
    keys.add(i.id);
    if(!Number.isFinite(i.signalKnownAt)||!["BUY","SELL"].includes(i.side)) throw Error("invalid intent");
    return i.signalKnownAt<at && i.riskAdmitted===true && i.signalActive===true;
  });
  const fallback=available.find(i=>i.id===incumbent);
  // Each event contains paired net log returns at common ex-ante capital, from a completed
  // nonoverlapping observation window simulated independently for both arms and costs.
  function evidence(i) {
    const rows=observations.filter(o=>o.knownAt<at&&o.context===context&&o.id===i.id&&o.configHash===i.configHash&&o.side===i.side);
    rows.sort((a,b)=>a.end-b.end||a.start-b.start);
    const used=rows.slice(-maxWindows);
    let last=-Infinity;
    for(const o of used){
      if(![o.start,o.end,o.knownAt,o.normalLog,o.stressLog].every(Number.isFinite)||o.start>=o.end||o.end>o.knownAt||o.start<last)throw Error("invalid/overlapping evidence");
      last=o.end;
    }
    return used;
  }
  const base=fallback?evidence(fallback):[];
  const candidates=[];
  for(const i of available){
    if(i===fallback)continue;
    const rows=evidence(i);
    const ref=new Map(base.map(o=>[`${o.start}:${o.end}`,o]));
    const paired=fallback?rows.filter(o=>ref.has(`${o.start}:${o.end}`)):rows;
    if(paired.length<minWindows)continue;
    let n=0,s=0,dn=0,ds=0;
    for(const o of paired){n+=o.normalLog;s+=o.stressLog;
      const b=ref.get(`${o.start}:${o.end}`);dn+=o.normalLog-(b?.normalLog??0);ds+=o.stressLog-(b?.stressLog??0);}
    const k=paired.length; n/=k;s/=k;dn/=k;ds/=k;
    if(n>0&&s>0&&dn>0&&ds>0)candidates.push({intent:i,normal:n,stress:s,normalImprovement:dn,stressImprovement:ds,n:k});
  }
  candidates.sort((a,b)=>b.normalImprovement-a.normalImprovement||b.stressImprovement-a.stressImprovement||(a.intent.id<b.intent.id?-1:a.intent.id>b.intent.id?1:0));
  if(candidates.length)return {status:"SELECT_CANDIDATE_SHADOW",id:candidates[0].intent.id,configHash:candidates[0].intent.configHash,side:candidates[0].intent.side,n:candidates[0].n};
  if(fallback)return {status:"RETAIN_INCUMBENT_SHADOW",id:fallback.id,configHash:fallback.configHash,side:fallback.side};
  return {status:"NO_ADMITTED_EVIDENCED_INTENT",id:null};
}
function selfTest(){
 const a={id:"native-buy",configHash:"frozen-a",side:"BUY",signalKnownAt:80,signalActive:true,riskAdmitted:true};
 const b={...a,id:"native-sell",configHash:"frozen-b",side:"SELL"};
 const evidence=(i,n,s)=>Array.from({length:20},(_,k)=>({id:i.id,configHash:i.configHash,side:i.side,context:"fixture-regime",start:k*2,end:k*2+1,knownAt:k*2+2,normalLog:n,stressLog:s}));
 const obs=[...evidence(a,.01,.005),...evidence(b,.03,.02)];
 const q={at:100,context:"fixture-regime",incumbent:a.id,intents:[a,b],observations:obs};
 const out=chooseStrategy(q),tests=[];
 const test=(name,ok)=>{if(!ok)throw Error(name);tests.push(name)};
 test("SELL selected on paired growth advantage",out.id===b.id&&out.configHash===b.configHash);
 test("BUY selected when evidence reverses",chooseStrategy({...q,incumbent:b.id,observations:[...evidence(a,.04,.03),...evidence(b,.01,.005)]}).id===a.id);
 test("cold start retains frozen incumbent",chooseStrategy({...q,observations:[]}).id===a.id);
 test("risk rejection retains incumbent",chooseStrategy({...q,intents:[a,{...b,riskAdmitted:false}]}).id===a.id);
 test("future signal ignored",chooseStrategy({...q,intents:[a,{...b,signalKnownAt:101}]}).id===a.id);
 test("exact same-time signal ignored",chooseStrategy({...q,intents:[a,{...b,signalKnownAt:100}]}).id===a.id);
 test("stress negative blocks promotion",chooseStrategy({...q,observations:[...evidence(a,.01,.005),...evidence(b,.04,-.01)]}).id===a.id);
 test("other context does not transfer",chooseStrategy({...q,context:"different"}).id===a.id);
 test("config identity unchanged",chooseStrategy({...q,intents:[a,{...b,configHash:"different"}]}).id===a.id);
 test("future outcomes do not affect selection",JSON.stringify(chooseStrategy({...q,observations:[...obs,{...obs[20],start:100,end:101,knownAt:102,normalLog:-99,stressLog:-99}]}))===JSON.stringify(out));
 test("prefix equivalence",JSON.stringify(chooseStrategy({...q,observations:obs.filter(o=>o.knownAt<q.at)}))===JSON.stringify(out));
 test("no forced entry",chooseStrategy({...q,intents:[{...a,signalActive:false},{...b,riskAdmitted:false}]}).id===null);
 test("incumbent not available allows qualified alternative",chooseStrategy({...q,intents:[b]}).id===b.id);
 test("unmatched windows retain incumbent",chooseStrategy({...q,observations:[...evidence(a,.01,.005),...evidence(b,.03,.02).map(o=>({...o,start:o.start+.1,end:o.end+.1}))]}).id===a.id);
 test("input permutation invariance",JSON.stringify(chooseStrategy({...q,intents:[b,a],observations:[...obs].reverse()}))===JSON.stringify(out));
 return tests;
}
export {chooseStrategy,selfTest};

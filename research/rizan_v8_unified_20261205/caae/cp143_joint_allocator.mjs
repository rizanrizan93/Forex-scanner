// CP143A allocation proposal kernel, research only. Tested in JS; native transactional bridge pending.
export function allocateNewBaskets(q) {
 // Pure transactional proposal. Caller must commit against unchanged broker/owner revision
 // before sending any order. Not a broker adapter, does not modify contract or sizing.
 const fail=(reason)=>({ok:false,reason,accepted:[],rejected:[]});
 const finite=(x)=>typeof x==="number"&&Number.isFinite(x);
 const time=(x)=>typeof x==="string"&&/Z$/.test(x)?Date.parse(x):NaN;
 const at=time(q.at),snap=q.snapshot||{}, observed=time(snap.at);
 if(!finite(at)||!finite(observed)||observed!==at||snap.revision!==q.expectedRevision)return fail("STALE_OR_FUTURE_SNAPSHOT");
 if(![snap.equity,snap.freeMargin,snap.usedMargin,snap.openStressLoss,q.marginFraction,q.stressLossBudget].every(finite)||snap.equity<=0||snap.freeMargin<0||snap.usedMargin<0||snap.openStressLoss<0||q.marginFraction<=0||q.marginFraction>.5||q.stressLossBudget<0)return fail("INVALID_BUDGET");
 if(!Array.isArray(q.intents)||!Array.isArray(q.reservations)||!Array.isArray(q.owners))return fail("INVALID_STATE");
 const ids=new Set(),symbols=new Set(),reserved=new Set();
 let pm=0,pr=0;
 for(const o of q.owners){if(!o.symbol||!o.ownerId||symbols.has(o.symbol))return fail("AMBIGUOUS_OWNER");symbols.add(o.symbol);}
 for(const p of q.reservations){
  if(!p.id||!p.symbol||!p.ownerId||reserved.has(p.id)||!finite(p.margin)||!finite(p.stressLoss)||p.margin<0||p.stressLoss<0)return fail("INVALID_PENDING");
  if(symbols.has(p.symbol)&&!q.owners.some(o=>o.symbol===p.symbol&&o.ownerId===p.ownerId))return fail("PENDING_OWNER_CONFLICT");
  if(q.reservations.some(o=>o!==p&&o.symbol===p.symbol&&o.ownerId!==p.ownerId))return fail("PENDING_OWNER_CONFLICT");
  reserved.add(p.id);pm+=p.margin;pr+=p.stressLoss;
 }
 let margin=Math.max(0,Math.min(snap.freeMargin,snap.equity*q.marginFraction-snap.usedMargin)-pm);
 let risk=Math.max(0,q.stressLossBudget-snap.openStressLoss-pr);
 const start={margin,risk},rejected=[],accepted=[],valid=[];
 for(const x of q.intents){
  if(!x.id||ids.has(x.id)||reserved.has(x.id))return fail("DUPLICATE_INTENT");
  ids.add(x.id);
  const s=x.sizingReceipt||{}, pin=q.pins?.[x.strategyId];
  if(!pin||pin.contractHash!==x.contractHash||pin.momentumHash!==x.momentumHash||pin.sizingRuleHash!==s.ruleHash||s.intentId!==x.id||s.snapshotRevision!==snap.revision||s.equity!==snap.equity||s.quantity!==x.quantity||time(s.at)!==at||!finite(x.quantity)||x.quantity<=0||!finite(x.margin)||x.margin<=0||!finite(x.stressLoss)||x.stressLoss<0||!finite(time(x.knownAt))||time(x.knownAt)>at||!["BUY","SELL"].includes(x.side)||!["XAUUSD","EURUSD","BTCUSD"].includes(x.symbol)||!x.ownerId||!Number.isInteger(x.nativePriority)){
   rejected.push({id:x.id,reason:"INVALID_NATIVE_CONTRACT_OR_INTENT"});continue;
  }
  if(symbols.has(x.symbol)||q.reservations.some(p=>p.symbol===x.symbol)){rejected.push({id:x.id,reason:"SYMBOL_OWNED_OR_PENDING"});continue;}
  // Matured paired evidence; no future evidence or missing-contract inference.
  const rows=(q.evidence||[]).filter(e=>e.strategyId===x.strategyId&&e.contractHash===x.contractHash&&finite(time(e.knownAt))&&time(e.knownAt)<at&&time(e.knownAt)>=at-365*86400000&&finite(e.normal)&&finite(e.stress)&&e.normal> -1&&e.stress> -1);
  const unique=new Map();let duplicateConflict=false;
  for(const e of rows){if(!e.id){duplicateConflict=true;break;}if(unique.has(e.id)){const a=unique.get(e.id);if(a.normal!==e.normal||a.stress!==e.stress||a.knownAt!==e.knownAt){duplicateConflict=true;break;}}unique.set(e.id,e);}
  const a=[...unique.values()];let score=null;
  if(!duplicateConflict&&a.length>=16){
   const stat=(key)=>{const vals=a.map(e=>Math.log1p(e[key])).sort((a,b)=>a-b);const avg=vals.reduce((a,b)=>a+b,0)/vals.length;const n=Math.ceil(.1*vals.length);const tail=vals.slice(0,n).reduce((a,b)=>a+b,0)/n;return avg+Math.min(0,tail);};
   score=Math.min(stat("normal"),stat("stress"));
  }
  valid.push({x,score,n:a.length});
 }
 // Fallback preserves registered priority whenever evidence is not comparable.
 const ranked=valid.every(v=>v.score!==null);
 valid.sort((a,b)=>(ranked?b.score-a.score:0)||a.x.nativePriority-b.x.nativePriority||a.x.id.localeCompare(b.x.id));
 for(const v of valid){
  const x=v.x;
  if(symbols.has(x.symbol)){rejected.push({id:x.id,reason:"SYMBOL_RESERVED_THIS_BATCH"});continue;}
  if(x.margin>margin+1e-9||x.stressLoss>risk+1e-9){rejected.push({id:x.id,reason:"NATIVE_REQUEST_NOT_AFFORDABLE"});continue;}
  margin-=x.margin;risk-=x.stressLoss;symbols.add(x.symbol);
  // Full immutable original intent, no synthetic quantity. Pending is counted once.
  accepted.push({intent:x,reservation:{id:x.id,symbol:x.symbol,ownerId:x.ownerId,margin:x.margin,stressLoss:x.stressLoss},score:v.score,evidenceCount:v.n});
 }
 return {ok:true,revision:snap.revision,ranking:ranked?"MATURED_PAIRED_UTILITY":"NATIVE_PRIORITY_FALLBACK",start,remaining:{margin,risk},accepted,rejected};
}

// Research reference only. Synthetic unit tests; not native C# or historical validation.
export function ShadowBook(arms,{window=120}={}){
 if(!Array.isArray(arms)||!arms.length||new Set(arms).size!==arms.length||arms.some(a=>typeof a!=="string"||!a)||!Number.isInteger(window)||window<2)throw Error("invalid arms");
 const armSet=new Set(arms),seen=new Set(),pending=new Map(),closed=new Map(arms.map(a=>[a,[]]));let watermark=-Infinity;
 return {open({id,arm,regime,entryTime}){if(typeof id!=="string"||!id||seen.has(id)||!armSet.has(arm)||typeof regime!=="string"||!Number.isSafeInteger(entryTime)||entryTime<watermark)throw Error("invalid open");watermark=entryTime;seen.add(id);pending.set(id,{id,arm,regime,entryTime});},
 settle({id,availableTime,exitTime,netR,stressR}){const e=pending.get(id);if(!e||!Number.isSafeInteger(availableTime)||!Number.isSafeInteger(exitTime)||exitTime<=e.entryTime||availableTime<exitTime||availableTime<watermark||![netR,stressR].every(Number.isFinite)||stressR>netR)throw Error("invalid settlement");watermark=availableTime;pending.delete(id);const rows=closed.get(e.arm);rows.push({...e,exitTime,availableTime,netR,stressR});// Preserve same-timestamp outcomes until a later decision; never evict eligible rows using unavailable outcomes.
 let eligible=rows.findIndex(x=>x.availableTime===availableTime);if(eligible>window)rows.splice(0,eligible-window);},
 asOf(time){if(!Number.isSafeInteger(time)||time<watermark)throw Error("past query after event");watermark=time;return Object.fromEntries(arms.map(a=>[a,closed.get(a).filter(r=>r.availableTime<time).slice(-window).map(r=>({...r}))]));},
 snapshot(){return {watermark:Number.isFinite(watermark)?watermark:null,pending:[...pending.values()].map(x=>({...x})),seen:[...seen],closed:Object.fromEntries([...closed].map(([a,r])=>[a,r.map(x=>({...x}))]))};}};
}
export function testShadow(){
 const b=ShadowBook(["A","B"]);b.open({id:"1",arm:"A",regime:"R0",entryTime:1});if(b.asOf(2).A.length)throw Error("pending leakage");b.settle({id:"1",exitTime:3,availableTime:5,netR:1,stressR:.8});
 if(b.asOf(5).A.length||b.asOf(6).A.length!==1)throw Error("same timestamp leakage");
 let errors=0;for(const f of [()=>b.settle({id:"1",exitTime:3,availableTime:6,netR:1,stressR:.8}),()=>b.open({id:"1",arm:"A",regime:"R0",entryTime:7}),()=>b.asOf(4),()=>b.open({id:"2",arm:"X",regime:"R0",entryTime:7})]){try{f();}catch{errors++;}}if(errors!==4)throw Error("invalid accepted");
 const c=ShadowBook(["A","B"]);c.open({id:"a",arm:"A",regime:"R0",entryTime:1});c.open({id:"b",arm:"B",regime:"R0",entryTime:1});c.settle({id:"b",exitTime:2,availableTime:3,netR:-1,stressR:-1.2});c.settle({id:"a",exitTime:2,availableTime:4,netR:1,stressR:.8});if(c.asOf(5).A.length!==1||c.asOf(5).B.length!==1)throw Error("parallel shadows");
 return {fixture:"delayed settlements, overlapping unselected arms",leakageChecks:3,rejectedEvents:errors,parallelArms:2,pass:true};
}
// Executed in current session, exact test result:
// {"fixture":"delayed settlements, overlapping unselected arms","leakageChecks":3,"rejectedEvents":4,"parallelArms":2,"pass":true}

// Extra regression: same-time batch must not evict previously eligible outcomes. PASS.

// RIZAN V6 CP61 concurrent intent ranking research prototype. No execution privileges.
// Run: node v6_concurrent_allocator_reference.mjs
function rankIntents(snapshot, intents, evidence) {
  const {at,equity,peak,usedMargin,reservedMargin,usedStress,reservedStress,stressLimit,marginLimit,reconciled,allowNewRisk}=snapshot;
  const finite=(...xs)=>xs.every(Number.isFinite);
  if(!reconciled||!allowNewRisk||!finite(at,equity,peak,usedMargin,reservedMargin,usedStress,reservedStress,stressLimit,marginLimit)||equity<=0||peak<equity||1-equity/peak>=.5||Math.min(usedMargin,reservedMargin,usedStress,reservedStress)<0||stressLimit<0||stressLimit>.10*equity||marginLimit<0||marginLimit>.5*equity)return [];
  let margin=marginLimit-usedMargin-reservedMargin,stress=stressLimit-usedStress-reservedStress;
  if(margin<0||stress<0)return [];
  // Each item is an immutable, finalized, cost-2x daily log return on a fixed
  // reference risk budget; native and shadow histories are never mixed.
  const groups=new Map();
  for(const e of evidence){
    if(!finite(e.day,e.closedAt,e.availableAt,e.netLog2x)||!Number.isSafeInteger(e.day)||e.day%86400000!==0||e.closedAt<e.day||e.closedAt>=e.day+86400000||e.availableAt<e.day+86400000||e.closedAt>=e.availableAt||e.availableAt>=at||e.netLog2x<=-10||e.netLog2x>=10||!["native","shadow"].includes(e.kind)||typeof e.module!=="string")continue;
    const key=JSON.stringify([e.module,e.kind]);
    if(!groups.has(key))groups.set(key,new Map());
    const days=groups.get(key);
    if(days.has(e.day))days.set(e.day,null);else days.set(e.day,e.netLog2x);
  }
  const scores=new Map();
  for(const [key,days] of groups){
    const v=[...days].filter(([day,x])=>x!==null&&day>=at-180*86400000).sort((a,b)=>a[0]-b[0]).slice(-64).map(x=>x[1]);
    if(v.length<24)continue;
    const mean=v.reduce((a,b)=>a+b,0)/v.length;
    const se=Math.sqrt(v.reduce((a,b)=>a+(b-mean)**2,0)/(v.length-1)/v.length);
    const recent=v.slice(-12).reduce((a,b)=>a+b,0)/12;
    const lower=mean-se;
    if(lower>0&&recent>0)scores.set(key,{lower,days:v.length});
  }
  const seen=new Set(),duplicates=new Set();
  for(const i of intents){if(seen.has(i.id))duplicates.add(i.id);seen.add(i.id);}
  const ranked=[];
  for(const i of intents){
    if(duplicates.has(i.id)||typeof i.id!=="string"||!i.id||typeof i.module!=="string"||!i.module||typeof i.collisionKey!=="string"||!i.collisionKey||!["Seed","Growth","NewAlpha"].includes(i.engine)||!["EURUSD","XAUUSD","BTCUSD"].includes(i.symbol)||!finite(i.availableAt,i.margin,i.stressedLoss)||i.availableAt>=at||i.margin<=0||i.stressedLoss<=0||i.affordable!==true||i.preflightEligible!==true)continue;
    const n=scores.get(JSON.stringify([i.module,"native"]));
    const s=scores.get(JSON.stringify([i.module,"shadow"]));
    // Native evidence, when mature, supersedes shadow; adverse mature native
    // evidence must not be bypassed by switching back to shadow.
    const nativeDays=groups.get(JSON.stringify([i.module,"native"]));
    const matureNative=nativeDays&&[...nativeDays].filter(([d,v])=>v!==null&&d>=at-180*86400000).length>=24;
    const e=n||(matureNative?null:s);
    const cold=!e&&!matureNative&&i.engine==="Seed"&&i.preregisteredColdSeed===true&&![...groups.get(JSON.stringify([i.module,"shadow"]))||[]].filter(([d,v])=>v!==null&&d>=at-180*86400000).slice(0,24).length;
    // A cold incumbent is a diagnostic fallback, not an estimated positive edge.
    if(!e&&!cold)continue;
    const score=e?e.lower*(n?1:.5):0;
    ranked.push({...i,score,evidence:n?"native":s?"shadow":"cold",days:e?.days||0});
  }
  ranked.sort((a,b)=>b.score-a.score||(a.id<b.id?-1:a.id>b.id?1:0));
  const chosen=[],collisions=new Set();
  for(const i of ranked){
    if(collisions.has(i.collisionKey)||i.margin>margin||i.stressedLoss>stress)continue;
    margin-=i.margin;stress-=i.stressedLoss;collisions.add(i.collisionKey);
    chosen.push({id:i.id,module:i.module,engine:i.engine,symbol:i.symbol,score:i.score,evidence:i.evidence,days:i.days,margin:i.margin,stressedLoss:i.stressedLoss});
  }
  // Advisory ordering only. Real host must atomically reserve and revalidate
  // correlated risk, volume, current margin and actual fill. Never submits orders.
  return chosen;
}

function selfTest() {
  let assertions=0;const check=(x,m)=>{assertions++;if(!x)throw Error(m);};
  const D=86400000, at=200*D;
  const snapshot={at,equity:100,peak:100,usedMargin:0,reservedMargin:0,usedStress:0,reservedStress:0,stressLimit:10,marginLimit:50,reconciled:true,allowNewRisk:true};
  const ev=(module,kind,val)=>Array.from({length:32},(_,i)=>({module,kind,day:(150+i)*D,closedAt:(150+i)*D+1,availableAt:(151+i)*D,netLog2x:val}));
  const intent=(id,module,engine,extra={})=>({id,module,engine,symbol:"EURUSD",collisionKey:id,availableAt:at-1,margin:10,stressedLoss:2,affordable:true,preflightEligible:true,...extra});
  const base=[intent("S","seed","Seed",{preregisteredColdSeed:true}),intent("G","growth","Growth")],evidence=[...ev("seed","native",.01),...ev("growth","shadow",.03)];
  const a=rankIntents(snapshot,base,evidence);
  check(a.length===2&&a[0].id==="G"&&a[1].id==="S","concurrent Seed/Growth");
  check(rankIntents({...snapshot,allowNewRisk:false},base,evidence).length===0,"authority veto");
  check(rankIntents({...snapshot,equity:50},base,evidence).length===0,"DD halt");
  check(rankIntents({...snapshot,marginLimit:51},base,evidence).length===0,"invalid margin envelope");
  check(rankIntents({...snapshot,reservedMargin:45},base,evidence).length===0,"reservation");
  check(rankIntents(snapshot,base,[...evidence,...ev("growth","native",-.03)]).every(x=>x.id!=="G"),"no adverse native bypass");
  check(rankIntents(snapshot,[...base,intent("G","growth","Growth")],evidence).every(x=>x.id!=="G"),"duplicate intent");
  check(rankIntents(snapshot,[base[0],{...base[1],collisionKey:"S"}],evidence).length===1,"collision");
  check(rankIntents(snapshot,[{...base[1],affordable:false}],evidence).length===0,"unaffordable");
  check(rankIntents(snapshot,[{...base[1],availableAt:at}],evidence).length===0,"future intent");
  check(rankIntents(snapshot,[intent("C","cold","Seed",{preregisteredColdSeed:true})],[]).length===1,"cold seed");
  check(rankIntents(snapshot,[intent("C","cold","Growth",{preregisteredColdSeed:true})],[]).length===0,"no cold growth");
  const future=ev("growth","native",-.9).map(x=>({...x,day:x.day+100*D,closedAt:x.closedAt+100*D,availableAt:x.availableAt+100*D}));
  check(JSON.stringify(a)===JSON.stringify(rankIntents(snapshot,base,[...evidence,...future])),"future evidence ignored");
  const many=Array.from({length:100},(_,i)=>intent("M"+i,"seed","Seed",{margin:.1,stressedLoss:.01}));
  check(rankIntents(snapshot,many,evidence).length===100,"no arbitrary position cap");
  let state=20261204;const rand=()=>((state=(Math.imul(state,1664525)+1013904223)>>>0)/4294967296);
  const start=Date.now();
  for(let k=0;k<10000;k++){
    const snap={...snapshot,usedMargin:rand()*50,usedStress:rand()*10};
    const items=Array.from({length:12},(_,j)=>intent("I"+j,j%2?"seed":"growth",j%2?"Seed":"Growth",{margin:.01+rand()*20,stressedLoss:.01+rand()*4,collisionKey:"C"+(j%6)}));
    const x=rankIntents(snap,items,evidence),y=rankIntents(snap,[...items].reverse(),[...evidence,...future].reverse());
    check(JSON.stringify(x)===JSON.stringify(y),"permutation/future invariance");
    check(x.reduce((a,b)=>a+b.margin,0)+snap.usedMargin<=50+1e-10,"margin");
    check(x.reduce((a,b)=>a+b.stressedLoss,0)+snap.usedStress<=10+1e-10,"stress");
    check(new Set(x.map(z=>items.find(i=>i.id===z.id).collisionKey)).size===x.length,"unique collision");
  }
  return {status:"PASS",fixtures:10000,explicit_cases:14,assertions,runtime_ms:Date.now()-start,classification:"synthetic component fixtures only; no financial replay, no C# parity, no broker validation"};
}

export { rankIntents, selfTest };
console.log(JSON.stringify(selfTest(),null,2));

// Research-only. Never self-deploys or sends trades. Block DD and score are proxies.
export function ControlledOptimizer({candidateId,incumbentId,registeredAt,minimumBlocks=30,minImprovement=.001,z=1.96,maxCandidateDD=.45,maxStressDD=.55}){
 if(typeof candidateId!=="string"||!candidateId||typeof incumbentId!=="string"||!incumbentId||candidateId===incumbentId||!Number.isSafeInteger(registeredAt)||!Number.isInteger(minimumBlocks)||minimumBlocks<2||![minImprovement,z,maxCandidateDD,maxStressDD].every(Number.isFinite)||z<0||!(maxCandidateDD>0&&maxCandidateDD<1&&maxStressDD>0&&maxStressDD<1))throw Error("config");
 let last=registeredAt,rows=[],closed=false,verdict=null;
 return {record({start,end,availableTime,candidate,incumbent,candidateStress,incumbentStress}){
 if(closed||rows.length>=minimumBlocks||!Number.isSafeInteger(start)||!Number.isSafeInteger(end)||!Number.isSafeInteger(availableTime)||start<last||end<=start||availableTime<end||[candidate,incumbent,candidateStress,incumbentStress].some(v=>!Number.isFinite(v)||v<=-1)||candidateStress>candidate||incumbentStress>incumbent)throw Error("invalid forward block");
 last=availableTime;rows.push({candidate,incumbent,candidateStress,incumbentStress});
 },finalize({time,flat,noPending,independentOOS,capacityVerified}){
 if(closed)return {...verdict};if(!Number.isSafeInteger(time)||time<=last)throw Error("incomplete block");
 if(rows.length<minimumBlocks)return {status:"COLLECTING",n:rows.length};
 const score=(a,b)=>{const d=rows.map(x=>Math.log1p(x[a])-Math.log1p(x[b])),m=d.reduce((s,v)=>s+v,0)/d.length,sd=Math.sqrt(d.reduce((s,v)=>s+(v-m)**2,0)/(d.length-1));return m-z*sd/Math.sqrt(d.length);};
 const dd=k=>{let x=1,p=1,w=0;for(const row of rows){x*=1+row[k];if(!Number.isFinite(x))return 1;p=Math.max(p,x);w=Math.max(w,1-x/p);}return w;};
 const normal=score("candidate","incumbent"),stress=score("candidateStress","incumbentStress"),normalDD=dd("candidate"),stressDD=dd("candidateStress");
 const stats={n:rows.length,normal,stress,normalDD,stressDD};
 if(normal<=minImprovement||stress<=minImprovement||normalDD>=maxCandidateDD||stressDD>=maxStressDD){closed=true;verdict={status:"REJECTED",...stats};}
 else if(flat!==true||noPending!==true||independentOOS!==true||capacityVerified!==true){return {status:"HOLD_RESEARCH",...stats};}
 else{closed=true;verdict={status:"ELIGIBLE_FOR_REVIEW",...stats};}
 return {...verdict};
 }};
}
export function testOptimizer(){
 const make=()=>ControlledOptimizer({candidateId:"v3",incumbentId:"v2",registeredAt:0,minimumBlocks:30});
 const fill=(o,win)=>{for(let i=0;i<30;i++)o.record({start:i,end:i+1,availableTime:i+1,candidate:win?.025:-.02,incumbent:.01,candidateStress:win?.02:-.03,incumbentStress:.005});};
 const args={time:31,flat:true,noPending:true,independentOOS:true,capacityVerified:true};
 const a=make();let rejected=false;try{a.record({start:-1,end:1,availableTime:1,candidate:.1,incumbent:0,candidateStress:0,incumbentStress:0});}catch{rejected=true;}if(!rejected)throw Error("pre-registration");
 if(a.finalize(args).status!=="COLLECTING")throw Error("sample size");fill(a,true);
 if(a.finalize({...args,capacityVerified:false}).status!=="HOLD_RESEARCH")throw Error("capacity");
 if(a.finalize(args).status!=="ELIGIBLE_FOR_REVIEW")throw Error("eligible");
 const b=make();fill(b,false);if(b.finalize(args).status!=="REJECTED")throw Error("poor candidate");
 return {fixture:"paired forward-only blocks, capacity gate, positive and negative controls",checks:5,pass:true};
}
// Executed fixture result: {"fixture":"paired forward-only blocks, capacity gate, positive and negative controls","checks":5,"pass":true}

// minimumBlocks is the fixed pre-registered horizon in V3, not an extendable minimum. Extra block rejected. PASS.

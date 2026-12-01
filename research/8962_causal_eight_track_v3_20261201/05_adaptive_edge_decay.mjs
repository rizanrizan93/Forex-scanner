// Research reference. Not calibrated or broker validated. No execution authority.
export function EdgeDecay({referenceMean,slack=.05,threshold=3,recoveryWindow=20,recoveryMean=.1,clip=3}){
 if(![referenceMean,slack,threshold,recoveryMean,clip].every(Number.isFinite)||slack<0||threshold<=0||clip<=0||!Number.isInteger(recoveryWindow)||recoveryWindow<2)throw Error("config");
 let last=-Infinity,loss=0,status="ACTIVE",recent=[],pauseTime=null;
 return {settled({time,stressR}){
 if(!Number.isSafeInteger(time)||time<=last||!Number.isFinite(stressR))throw Error("invalid event");last=time;
 const r=Math.max(-clip,Math.min(clip,stressR));
 if(status==="ACTIVE"){
  loss=Math.max(0,loss+referenceMean-r-slack);
  if(loss>=threshold){status="DECAY";pauseTime=time;recent=[];}
 }else{
  recent.push(r);if(recent.length>recoveryWindow)recent.shift();
  if(recent.length===recoveryWindow&&recent.reduce((a,b)=>a+b,0)/recent.length>=recoveryMean){status="RECOVERY_CANDIDATE";}
  else status="DECAY";
 }
 return {status,cusum:loss,pauseTime,newShadowSamples:recent.length};
 },approveRecovery({time,independentGate}){
 if(!Number.isSafeInteger(time)||time<=last)throw Error("invalid approval time");
 if(status!=="RECOVERY_CANDIDATE"||independentGate!==true)return false;
 status="ACTIVE";last=time;loss=0;recent=[];pauseTime=null;return true;
 }};
}
export function testDecay(){
 const d=EdgeDecay({referenceMean:.2,recoveryWindow:10});
 let t=0;const feed=v=>d.settled({time:++t,stressR:v});
 for(let i=0;i<25;i++)if(feed(.25).status!=="ACTIVE")throw Error("false decay");
 let k;for(let i=0;i<5;i++)k=feed(-1);if(k.status!=="DECAY")throw Error("missed decay");
 for(let i=0;i<10;i++)k=feed(.4);if(k.status!=="RECOVERY_CANDIDATE")throw Error("recovery");
 if(d.approveRecovery({time:t+1,independentGate:false}))throw Error("unapproved");
 if(!d.approveRecovery({time:++t,independentGate:true})||feed(.3).status!=="ACTIVE")throw Error("approved");
 return {fixture:"stable edge, sudden adverse break, shadow-only recovery",observations:t,checks:5,pass:true};
}
// Executed fixture result: {"fixture":"stable edge, sudden adverse break, shadow-only recovery","observations":42,"checks":5,"pass":true}

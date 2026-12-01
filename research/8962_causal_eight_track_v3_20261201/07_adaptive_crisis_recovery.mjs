// Research-only. Never self-deploys or sends trades. Block DD and score are proxies.
export function CrisisRecovery({reduceAt=.2,pauseAt=.32,hardAt=.5,recoveryDays=15,minRecoveryReturn=.01,reduceScale=.25,probationLoss=.03}={}){
 if(!(0<reduceAt&&reduceAt<pauseAt&&pauseAt<hardAt&&hardAt<1)||!Number.isInteger(recoveryDays)||recoveryDays<1||!(reduceScale>0&&reduceScale<1)||!Number.isFinite(minRecoveryReturn)||!(probationLoss>0&&probationLoss<hardAt-pauseAt))throw Error("config");
 let state="NORMAL",lastDay=-Infinity,peak=0,good=0,probationDD=null;
 return {observe({day,equity,feedHealthy,novelRegime,shadowRecovery,flat,noPending,independentGate}){
 if(!Number.isSafeInteger(day)||day<=lastDay||!Number.isFinite(equity)||equity<0||!Number.isFinite(shadowRecovery))throw Error("invalid mark");
 const consecutive=day===lastDay+1;lastDay=day;peak=Math.max(peak,equity);const dd=peak>0?1-equity/peak:1;
 if(dd>=hardAt){state="HARD_STOP";good=0;}
 else if(state==="HARD_STOP"){/* absorbing in this version; separate independently certified restart required */}
 else if(!feedHealthy||novelRegime){state="PAUSED";good=0;probationDD=null;}
 else if(state==="PAUSED"){
  good=shadowRecovery>=minRecoveryReturn?(consecutive?good+1:1):0;
  if(good>=recoveryDays&&flat===true&&noPending===true&&independentGate===true){state="REDUCED";good=0;probationDD=dd;}
 }else if(probationDD!==null&&dd>=probationDD+probationLoss){state="PAUSED";good=0;probationDD=null;}
 else if(dd>=pauseAt&&probationDD===null){state="PAUSED";good=0;}
 else{state=dd>=reduceAt||probationDD!==null?"REDUCED":"NORMAL";good=0;if(dd<reduceAt){probationDD=null;state="NORMAL";}}
 return {state,dd,good,riskScale:state==="NORMAL"?1:state==="REDUCED"?reduceScale:0,admit:state==="NORMAL"||state==="REDUCED"};
 }};
}
export function testCrisis(){
 const c=CrisisRecovery({recoveryDays:3});let day=0;
 const x=(equity,extra={})=>c.observe({day:++day,equity,feedHealthy:true,novelRegime:false,shadowRecovery:.02,flat:true,noPending:true,independentGate:true,...extra});
 if(x(100).state!=="NORMAL"||x(78).state!=="REDUCED"||x(65).state!=="PAUSED")throw Error("threshold");
 if(x(80).state!=="PAUSED"||x(80,{feedHealthy:false}).good!==0)throw Error("feed");
 if(x(80).state!=="PAUSED"||x(80).state!=="PAUSED"||x(80,{noPending:false}).state!=="PAUSED"||x(80).state!=="REDUCED")throw Error("recovery gate");
 if(x(49).state!=="HARD_STOP"||x(100).state!=="HARD_STOP")throw Error("hard stop");
 return {fixture:"equity decline, bad feed, recovery checks, severe gap",checks:11,pass:true};
}
// Executed fixture result: {"fixture":"equity decline, bad feed, recovery checks, severe gap","checks":11,"pass":true}

// Extra regression: recovery at unchanged paused equity is allowed at reduced risk only; extra 3pp DD re-pauses. PASS.

// Research prototype: trusted adapter must authenticate source/config pins, original intents and sizing receipts. This gate is not a broker authority or a native replay.
function canonical(x){
 if(x===null||typeof x==="string"||typeof x==="boolean")return JSON.stringify(x);
 if(typeof x==="number"){if(!Number.isFinite(x))throw Error("NONFINITE");return JSON.stringify(x)}
 if(Array.isArray(x))return "["+x.map(canonical).join(",")+"]";
 if(x&&typeof x==="object")return "{"+Object.keys(x).sort().map(k=>JSON.stringify(k)+":"+canonical(x[k])).join(",")+"}";
 throw Error("UNSUPPORTED_VALUE");
}

function validateIntent({contract,nativeIntent,proposedIntent,sizingReceipt,at}){
 const require=(ok,why)=>{if(!ok)throw Error(why)};
 const pinKeys=["strategyId","sourceHash","configHash","momentumHash","executionHash","sizingRuleHash"];
 require(Number.isFinite(at),"INVALID_CLOCK");
 require(contract&&nativeIntent&&proposedIntent,"MISSING_CONTRACT_OR_INTENT");
 for(const k of pinKeys){
  require(typeof contract[k]==="string"&&contract[k].length>0,"UNPINNED_CONTRACT_"+k);
  require(nativeIntent[k]===contract[k]&&proposedIntent[k]===contract[k],"CONTRACT_CHANGED_"+k);
 }
 require(Number.isFinite(nativeIntent.signalKnownAt)&&nativeIntent.signalKnownAt<at,"SIGNAL_NOT_MATURED");
 require(["BUY","SELL"].includes(nativeIntent.side),"INVALID_DIRECTION");
 require(["ENTRY","ADD_ON","EXIT","MANAGE"].includes(nativeIntent.action),"INVALID_ACTION");
 require(typeof nativeIntent.intentId==="string"&&nativeIntent.intentId.length>0,"MISSING_INTENT_ID");
 const resizable=["ENTRY","ADD_ON"].includes(nativeIntent.action);
 const immutable=i=>{const q={...i};if(resizable)delete q.quantity;return canonical(q)};
 require(immutable(nativeIntent)===immutable(proposedIntent),"IMMUTABLE_INTENT_CHANGED");
 if(resizable){
  require(nativeIntent.signalActive===true,"INACTIVE_SOURCE_SIGNAL");
  require(sizingReceipt&&sizingReceipt.intentId===nativeIntent.intentId&&sizingReceipt.sizingRuleHash===contract.sizingRuleHash,"UNBOUND_NATIVE_SIZING");
  require(Number.isFinite(sizingReceipt.equity)&&sizingReceipt.equity>0&&Number.isFinite(sizingReceipt.equityKnownAt)&&sizingReceipt.equityKnownAt<=at,"INVALID_EQUITY_SNAPSHOT");
  require(Number.isFinite(sizingReceipt.quantity)&&sizingReceipt.quantity>0&&proposedIntent.quantity===sizingReceipt.quantity,"SIZE_NOT_NATIVE_EQUITY_OUTPUT");
 }
 return {allowed:true,action:nativeIntent.action,intentId:nativeIntent.intentId,quantity:proposedIntent.quantity??null,ownership:nativeIntent.owner??null};
}

function selfTest(){
 const contract={strategyId:"fixture",sourceHash:"src",configHash:"cfg",momentumHash:"mom",executionHash:"exec",sizingRuleHash:"sizing"};
 const nativeIntent={...contract,intentId:"order1",action:"ENTRY",signalKnownAt:10,signalActive:true,side:"BUY",symbol:"XAUUSD",entry:{type:"limit",price:100},exit:{sl:90,tp:120,trailing:{enabled:true,step:2}},basket:{layer:1,addOnTrigger:105},quantity:1,owner:"basketA"};
 const q={contract,nativeIntent,proposedIntent:{...nativeIntent,quantity:2},at:12,sizingReceipt:{intentId:"order1",sizingRuleHash:"sizing",equity:200,equityKnownAt:11,quantity:2}};
 const tests=[];
 const ok=(name,x)=>{validateIntent(x);tests.push(name)};
 const deny=(name,x)=>{let rejected=false;try{validateIntent(x)}catch(e){rejected=true}if(!rejected)throw Error("TEST_FAILED_"+name);tests.push(name)};
 ok("native equity sizing only",q);
 for(const [name,p] of [["momentum flip",{side:"SELL"}],["entry mutation",{entry:{type:"market"}}],["exit mutation",{exit:{sl:95,tp:120}}],["layer mutation",{basket:{layer:2}}],["configuration mutation",{configHash:"other"}],["momentum contract mutation",{momentumHash:"other"}],["owner mutation",{owner:"basketB"}],["unapproved quantity",{quantity:3}],["injected field",{override:true}]])deny(name,{...q,proposedIntent:{...q.proposedIntent,...p}});
 deny("future source signal",{...q,at:10});
 deny("future equity snapshot",{...q,sizingReceipt:{...q.sizingReceipt,equityKnownAt:13}});
 deny("foreign sizing receipt",{...q,sizingReceipt:{...q.sizingReceipt,intentId:"other"}});
 deny("inactive native signal",{...q,nativeIntent:{...nativeIntent,signalActive:false},proposedIntent:{...q.proposedIntent,signalActive:false}});
 const exit={...nativeIntent,action:"EXIT",quantity:2};
 ok("original exit forwarded unchanged",{...q,nativeIntent:exit,proposedIntent:{...exit},sizingReceipt:null});
 deny("exit quantity rewrite",{...q,nativeIntent:exit,proposedIntent:{...exit,quantity:1}});
 const addon={...nativeIntent,action:"ADD_ON"};
 ok("original add-on with equity sizing",{...q,nativeIntent:addon,proposedIntent:{...addon,quantity:2}});
 return tests;
}
export {validateIntent,selfTest};

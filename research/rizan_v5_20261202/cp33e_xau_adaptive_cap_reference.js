// Research-only policy prototype. Not integrated into C# replay or order submission.
function cap(mode,symbol,peak,authorityDd,equity){
 if(!["CONTROL","STATIC06_MARGIN40","STATIC07_MARGIN40","XAU_ONLY_ADAPTIVE_CAP_MARGIN40"].includes(mode))throw new Error("unknown mode");
 if(!["XAUUSD","EURUSD","BTCUSD"].includes(symbol))throw new Error("unknown symbol");
 if(![peak,authorityDd,equity].every(Number.isFinite)||peak<=0||equity<=0||authorityDd<0||authorityDd>1)return 0;
 if(mode==="CONTROL")return .04;
 if(mode==="STATIC06_MARGIN40")return .06;
 if(mode==="STATIC07_MARGIN40")return .07;
 if(symbol!=="XAUUSD")return .04;
 const dd=Math.max(authorityDd,Math.max(0,1-equity/peak));
 return Math.min(.08,Math.max(.04,.08-.04*Math.min(1,Math.max(0,(dd-.05)/.20))));
}
function tests(cap){
 let checks=0;const check=(x)=>{checks++;if(!x)throw new Error("assert "+checks)};
 let prev=.08;
 for(let i=0;i<10000;i++){const dd=i/10000,e=10000*(1-dd),x=cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","XAUUSD",10000,dd,e);check(x>=.04&&x<=.08);check(x<=prev+1e-12);check(Math.abs(x-cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","XAUUSD",10000,0,e))<1e-12);check(cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","EURUSD",10000,dd,e)===.04);check(cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","BTCUSD",10000,dd,e)===.04);prev=x}
 for(const mode of ["CONTROL","STATIC06_MARGIN40","STATIC07_MARGIN40","XAU_ONLY_ADAPTIVE_CAP_MARGIN40"]){for(const symbol of ["XAUUSD","EURUSD","BTCUSD"]){for(const [p,d,e] of [[0,0,100],[-1,0,100],[100,-.01,100],[100,1.01,100],[100,0,0],[100,0,NaN],[Infinity,0,100],[100,NaN,100]])check(cap(mode,symbol,p,d,e)===0)}}
 check(cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","XAUUSD",100,0,100)===.08);check(cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","XAUUSD",100,.3,100)===.04);
 check(Math.abs(cap("XAU_ONLY_ADAPTIVE_CAP_MARGIN40","XAUUSD",100,.15,100)-.06)<1e-12);
 return checks;
}
console.log(JSON.stringify({checks:tests(cap),status:'PASS_REFERENCE_POLICY_ONLY'}));

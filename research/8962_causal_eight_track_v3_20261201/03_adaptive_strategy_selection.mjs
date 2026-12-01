// Research-only selection kernel; scores are heuristic, not calibrated confidence intervals.
export function selectStrategy({time,regime,book,armMeta,minimum=20,z=1.64,incumbent=null,minScore=0}){
 if(!Number.isSafeInteger(time)||!Number.isInteger(minimum)||minimum<2||!Number.isFinite(z)||z<0||!Number.isFinite(minScore))throw Error("invalid selection config");
 if(regime==="UNKNOWN")return {family:null,arm:null,reason:"NOVEL_REGIME",scores:[]};
 const scores=[];
 for(const [arm,meta] of Object.entries(armMeta)){
  if(!meta||typeof meta.family!=="string"||!Array.isArray(book[arm]))throw Error("bad arm");
  const r=book[arm].filter(x=>x.availableTime<time&&x.regime===regime).map(x=>x.stressR);
  if(r.some(x=>!Number.isFinite(x)))throw Error("bad R");if(r.length<minimum)continue;
  const mean=r.reduce((a,b)=>a+b,0)/r.length,sd=Math.sqrt(r.reduce((a,b)=>a+(b-mean)**2,0)/(r.length-1));
  scores.push({arm,family:meta.family,n:r.length,mean,score:mean-z*sd/Math.sqrt(r.length)});
 }
 scores.sort((a,b)=>b.score-a.score||Number(b.arm===incumbent)-Number(a.arm===incumbent)||(a.arm<b.arm?-1:a.arm>b.arm?1:0));
 const best=scores[0];return best&&best.score>minScore?{family:best.family,arm:best.arm,reason:"STRESS_SCORE",scores}:{family:null,arm:null,reason:"INSUFFICIENT_EDGE",scores};
}
export function testStrategy(){
 const meta={a:{family:"trend"},b:{family:"range"},c:{family:"trend"}};
 const rows=(v,n=24)=>Array.from({length:n},(_,i)=>({regime:"R0",availableTime:i,stressR:v+(i%2?.03:-.03)}));
 const book={a:rows(.3),b:rows(.1),c:rows(2,5)};
 let k=selectStrategy({time:30,regime:"R0",book,armMeta:meta});
 if(k.arm!=="a")throw Error("maturity");
 book.b.push(...Array.from({length:30},()=>({regime:"R0",availableTime:30,stressR:1000})));
 if(selectStrategy({time:30,regime:"R0",book,armMeta:meta}).arm!=="a")throw Error("future leakage");
 if(selectStrategy({time:30,regime:"UNKNOWN",book,armMeta:meta}).arm!==null||selectStrategy({time:30,regime:"R1",book,armMeta:meta}).arm!==null)throw Error("abstention");
 return {fixture:"three competing arms and same-time unavailable profit",checks:4,pass:true};
}
// Executed fixture result: {"fixture":"three competing arms and same-time unavailable profit","checks":4,"pass":true}

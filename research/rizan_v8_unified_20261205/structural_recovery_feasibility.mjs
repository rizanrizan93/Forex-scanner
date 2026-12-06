// Research-only standalone feasibility prototype. No broker orders or market replay.
function recoveryUnits(x){
 const fields=["equity","balance","peak","margin","reservedMargin","openRisk","reservedRisk","symbolRisk","desired","minimum","step","riskPerUnit","costPerUnit","marginPerUnit","decisionTime","freezeDD","haltDD","reserveFraction","symbolCap","portfolioCap"];
 if(fields.some(k=>!Number.isFinite(x[k])||x[k]<0))return 0;
 if(!x.healthy||x.halted||x.equity<=0||x.balance<=0||x.peak<x.equity||x.minimum<=0||x.step<=0||x.riskPerUnit<=0||x.marginPerUnit<=0||x.freezeDD<.45||x.freezeDD>=x.haltDD||x.haltDD>.55||x.reserveFraction<.01||x.reserveFraction>.05||x.symbolCap<=0||x.symbolCap>.04||x.portfolioCap<x.symbolCap||x.portfolioCap>.10||x.symbolRisk>x.openRisk+x.reservedRisk)return 0;
 const dd=1-x.equity/x.peak;
 if(dd<.30-1e-12||dd>=x.freezeDD-1e-12||!Array.isArray(x.evidence))return 0;
 const e=x.evidence.filter(o=>Number.isFinite(o.at)&&o.at<x.decisionTime&&Number.isFinite(o.normal)&&Number.isFinite(o.stress)).sort((a,b)=>a.at-b.at).slice(-32);
 if(e.length<16)return 0;
 const lower=k=>{const m=e.reduce((s,o)=>s+o[k],0)/e.length;return m-Math.sqrt(e.reduce((s,o)=>s+(o[k]-m)**2,0)/(e.length-1)/e.length)};
 if(lower("normal")<=0||lower("stress")<=0)return 0;
 const r=x.openRisk+x.reservedRisk,m=x.margin+x.reservedMargin,floor=x.peak*(1-x.haltDD+x.reserveFraction),scale=.35;
 const maxSteps=Math.floor(x.desired/x.step+1e-10);
 if(!Number.isSafeInteger(maxSteps)||maxSteps<1)return 0;
 function fits(n){const q=n*x.step,c=Math.min(x.balance,x.equity-q*x.costPerUnit);return c>0&&x.equity-q*x.costPerUnit-1.5*(r+q*x.riskPerUnit)>=floor&&1.5*(r+q*x.riskPerUnit)<=c*x.portfolioCap*scale&&1.5*(x.symbolRisk+q*x.riskPerUnit)<=c*x.symbolCap*scale&&m+q*x.marginPerUnit<=c*.50*scale;}
 if(!fits(0))return 0;
 let lo=0,hi=maxSteps;while(lo<hi){const mid=lo+Math.ceil((hi-lo)/2);if(fits(mid))lo=mid;else hi=mid-1}
 const q=lo*x.step;return q>=x.minimum&&fits(lo)?q:0;
}
function selfTest(){
 const evidence=Array.from({length:32},(_,i)=>({at:i,normal:.015+(i%3)*.001,stress:.005+(i%3)*.001}));
 const b={equity:96234.06396338908,balance:96234.06396338908,peak:174929.9104473502,margin:0,reservedMargin:0,openRisk:0,reservedRisk:0,symbolRisk:0,desired:100000,minimum:1,step:1,riskPerUnit:1,costPerUnit:.1,marginPerUnit:5,decisionTime:100,healthy:true,halted:false,evidence,freezeDD:.50,haltDD:.55,reserveFraction:.02,symbolCap:.04,portfolioCap:.10};
 const assert=(v,n)=>{if(!v)throw Error(n)};
 const q=recoveryUnits(b);assert(q>0,"activation");
 assert(recoveryUnits({...b,halted:true})===0,"latched_halt");assert(recoveryUnits({...b,healthy:false})===0,"unhealthy");assert(recoveryUnits({...b,decisionTime:10})===0,"insufficient_matured");
 assert(recoveryUnits({...b,evidence:[...evidence,{at:100,normal:-100,stress:-100}]})===q,"strict_maturity");assert(recoveryUnits({...b,evidence:evidence.map(o=>({...o,stress:-.01}))})===0,"negative_stress");
 assert(recoveryUnits({...b,freezeDD:.45,equity:b.peak*.55,balance:b.peak*.55})===0,"freeze");assert(recoveryUnits({...b,minimum:1e6})===0,"broker_minimum");
 let count=0,active=0;
 for(const d of [.30,.35,.40,.449,.45,.47,.49,.50,.52,.54,.55])for(const equity of [100,1000,10000,100000,1e6])for(const rr of [0,.001,.01,.03])for(const mr of [0,.05,.15,.4])for(const cost of [.001,.1,1])for(const freeze of [.45,.48,.50,.52])for(const reserve of [.01,.02,.03]){
 const x={...b,equity,balance:equity,peak:equity/(1-d),openRisk:equity*rr,symbolRisk:equity*rr/2,margin:equity*mr,costPerUnit:cost,freezeDD:freeze,reserveFraction:reserve};
 const u=recoveryUnits(x);count++;
 if(u>0){active++;const c=Math.min(x.balance,x.equity-u*x.costPerUnit);assert(u<=x.desired&&u%x.step===0&&u>=x.minimum,"units");assert(x.equity-u*x.costPerUnit-1.5*(x.openRisk+u*x.riskPerUnit)>=x.peak*(1-x.haltDD+x.reserveFraction)-1e-8,"peak_floor");assert(x.margin+u*x.marginPerUnit<=c*.5*.35+1e-8,"margin");assert(1.5*(x.openRisk+u*x.riskPerUnit)<=c*.1*.35+1e-8,"risk");assert(1.5*(x.symbolRisk+u*x.riskPerUnit)<=c*.04*.35+1e-8,"symbol");assert(d<freeze+1e-12,"freeze_grid");}
 }
 return {status:"PASS_SYNTHETIC_CONSTRAINT_TEST_NOT_NATIVE_REPLAY",grid_cases:count,active_cases:active,unit_tests:8,illustrative_cp38_state_units:q,illustrative_assumptions:{risk_per_unit:1,cost_per_unit:.1,margin_per_unit:5,evidence:"synthetic positive paired log returns",freeze_dd:.50,halt_dd:.55,reserve_fraction:.02}};
}
console.log(JSON.stringify(selfTest(),null,2));
export {recoveryUnits,selfTest};

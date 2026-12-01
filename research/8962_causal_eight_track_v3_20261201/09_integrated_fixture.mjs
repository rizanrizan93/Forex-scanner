import {RegimeDiscovery,testRegime} from './01_regime_discovery.mjs';
import {ShadowBook,testShadow} from './02_continuous_shadow_learning.mjs';
import {selectStrategy,testStrategy} from './03_adaptive_strategy_selection.mjs';
import {ConfigurationGate,testConfiguration} from './04_adaptive_configuration_selection.mjs';
import {EdgeDecay,testDecay} from './05_adaptive_edge_decay.mjs';
import {allocateCapital,testAllocation} from './06_adaptive_capital_allocation.mjs';
import {CrisisRecovery,testCrisis} from './07_adaptive_crisis_recovery.mjs';
import {ControlledOptimizer,testOptimizer} from './08_controlled_self_optimization.mjs';

function integratedReplay(seed=1,days=360){
 const arms=["a","b","c"],armMeta={a:{family:"trend"},b:{family:"range"},c:{family:"stress"}};
 const regime=RegimeDiscovery({warmup:10,novelty:1.5}),book=ShadowBook(arms,{window:100}),gate=ConfigurationGate({initial:"a",minimum:12,confirmations:2,cooldown:15,improvement:.03}),decay=Object.fromEntries(arms.map(a=>[a,EdgeDecay({referenceMean:.12,threshold:4,recoveryWindow:12})])),crisis=CrisisRecovery({recoveryDays:5}),opt=ControlledOptimizer({candidateId:"v3",incumbentId:"fixed-a",registeredAt:0,minimumBlocks:days});
 let s=seed>>>0;const rnd=()=>{s=(Math.imul(s,1664525)+1013904223)>>>0;return s/4294967296;};
 let equity=100,base=100,peak=100,dd=0,basePeak=100,baseDD=0,trades=0,prev=null,version=0,states=Object.fromEntries(arms.map(a=>[a,"ACTIVE"])),trace=[];
 for(let day=0;day<days;day++){
  const t=day*4+1;
  if(prev){for(const a of arms){book.settle({id:`${day-1}:${a}`,exitTime:t-1,availableTime:t,netR:prev.r[a],stressR:prev.r[a]-.08});states[a]=decay[a].settled({time:t,stressR:prev.r[a]-.08}).status;
 // Mock external recertification solely to exercise the synthetic state transition; never production evidence.
 if(states[a]==="RECOVERY_CANDIDATE"&&decay[a].approveRecovery({time:t+1,independentGate:true}))states[a]="ACTIVE";}version++;}
  const phase=Math.floor(day/90)%4,centers=[[0,0,0],[4,3,4],[-4,-3,-4],[0,0,0]],features=centers[phase].map(x=>x+(rnd()-.5)*.2);
  const rg=regime.observe(t,features),rows=book.asOf(t+1);
  const best=selectStrategy({time:t+1,regime:rg.regime,book:rows,armMeta,minimum:12,z:1});
  const eligible=best.scores.filter(x=>states[x.arm]==="ACTIVE");
  const conf=gate.evaluate({time:t+1,scores:eligible,flat:true,noPending:true,evidenceVersion:version});
  const recoveryRows=eligible.length?rows[eligible[0].arm].filter(x=>x.regime===rg.regime).slice(-12):[];
 const shadowRecovery=recoveryRows.length===12?recoveryRows.reduce((sum,x)=>sum+.006*x.stressR,0):0;
 const mockRecoveryGate=recoveryRows.length===12&&eligible[0]?.score>0;
 const health=crisis.observe({day,equity,feedHealthy:day!==150,novelRegime:rg.regime==="UNKNOWN",shadowRecovery,flat:true,noPending:true,independentGate:mockRecoveryGate});
  const pick=eligible.find(x=>x.arm===conf.active);
  const a=allocateCapital({candidates:pick&&conf.admit&&health.admit?[{id:pick.arm,group:"SHARED",score:pick.score,eligible:true,marginPerRisk:20,minRisk:.0005}]:[],totalRisk:.006*health.riskScale,maxArm:.006,groupCaps:{SHARED:.006},positions:0,pending:0,marginFraction:0});
  if(a.allocations.reduce((x,y)=>x+y.risk,0)>.006*health.riskScale+1e-12||(!health.admit&&a.allocations.length)||rg.regime==="UNKNOWN"&&a.allocations.length)throw Error("integrated risk invariant");
  const chosen=a.allocations[0];if(chosen)trades++;
  // Generate the next-period synthetic outcomes only AFTER admission. All arms settle on next loop.
  const means=[[.55,-.1,-.2],[-.3,.65,-.15],[-.6,-.35,.65],[-.35,.25,.1]][phase];
  const r=Object.fromEntries(arms.map((x,i)=>[x,means[i]+(rnd()-.5)*1.8-(day===240?5:0)]));
  for(const x of arms)book.open({id:`${day}:${x}`,arm:x,regime:rg.regime,entryTime:t+2});
  const ret=chosen?chosen.risk*r[chosen.id]:0,stress=chosen?chosen.risk*(r[chosen.id]-.08):0,control=.006*r.a,controlStress=.006*(r.a-.08);
  equity*=1+ret;base*=1+control;peak=Math.max(peak,equity);dd=Math.max(dd,1-equity/peak);basePeak=Math.max(basePeak,base);baseDD=Math.max(baseDD,1-base/basePeak);
  opt.record({start:t,end:t+2,availableTime:t+3,candidate:ret,incumbent:control,candidateStress:stress,incumbentStress:controlStress});
  trace.push({day,regime:rg.regime,choice:chosen?.id??null,risk:chosen?.risk??0,state:health.state,active:conf.active,equity,base});prev={r};
 }
 const review=opt.finalize({time:days*4+4,flat:true,noPending:true,independentOOS:false,capacityVerified:false});
 if(review.status==="ELIGIBLE_FOR_REVIEW")throw Error("synthetic promotion");
 return {equity,base,dd,baseDD,trades,review:review.status,trace};
}

function testIntegration(){
 const all=integratedReplay(7,360);let prefixes=0;
 for(const cut of [20,90,150,240,300]){const sub=integratedReplay(7,cut);if(JSON.stringify(sub.trace)!==JSON.stringify(all.trace.slice(0,cut)))throw Error("integration prefix");prefixes++;}
 const simulations=Array.from({length:100},(_,i)=>integratedReplay(i+1,360));
 const avg=k=>simulations.reduce((s,r)=>s+r[k],0)/simulations.length;
 const percentile=(k,p)=>simulations.map(x=>x[k]).sort((a,b)=>a-b)[Math.ceil(p*simulations.length)-1];
 return {classification:"SYNTHETIC_REFERENCE_FIXTURE_ONLY",prefixes,paths:simulations.length,daysPerPath:360,avgEnd:avg("equity"),avgFixedEnd:avg("base"),avgTrades:avg("trades"),adaptiveDDP95:percentile("dd",.95),fixedDDP95:percentile("baseDD",.95),adaptiveOutperform:simulations.filter(x=>x.equity>x.base).length,zeroTradePaths:simulations.filter(x=>x.trades===0).length,reviewEligible:simulations.filter(x=>x.review==="ELIGIBLE_FOR_REVIEW").length,pass:true};
}
console.log(JSON.stringify({units:[testRegime(),testShadow(),testStrategy(),testConfiguration(),testDecay(),testAllocation(),testCrisis(),testOptimizer()],integrated:testIntegration()},null,2));

// Mock recertification in this fixture is deliberately not independent OOS evidence. No candidate promotion allowed.

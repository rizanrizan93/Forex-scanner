// CP120B offline annual growth audit. No selection or order authority.
// Input must be from continuous shared-wallet runs, identical cutoffs, no deposits/resets.
// Annual snapshots must be reconstructed from native marks at boundary using only elapsed data;
// this module does not verify snapshot provenance or that upstream paths are continuous.
// Strict positive growth each observed year is a research goal, not a calendar runtime rule.
function annualGrowthAudit({normal,stress,firstYear=2012,lastYear=2026,initial=100,risk,cutoff="2026-11-13T03:00:00Z"}){
  // Evaluation only, after replay. Never expose annual outcomes to live selector.
  if(!Number.isInteger(firstYear)||!Number.isInteger(lastYear)||lastYear<firstYear||!Number.isFinite(initial)||initial<=0||!Number.isFinite(Date.parse(cutoff)))throw Error("invalid audit range");
  function arm(rows){
    if(rows.length!==lastYear-firstYear+1)throw Error("incomplete annual path");
    let prior=initial,priorEquity=initial,streak=0,maxStreak=0;
    const annual=rows.map((r,i)=>{
      if(r.year!==firstYear+i||![r.balance,r.equity].every(x=>Number.isFinite(x)&&x>0))throw Error("invalid annual mark");
      if(r.asOf!==(r.year===lastYear?cutoff:`${r.year+1}-01-01T00:00:00Z`))throw Error("unmatched year boundary");
      const balanceReturn=r.balance/prior-1,equityReturn=r.equity/priorEquity-1;
      const positive=balanceReturn>0&&equityReturn>0;
      streak=positive?0:streak+1;maxStreak=Math.max(streak,maxStreak);
      prior=r.balance;priorEquity=r.equity;
      return {year:r.year,partial:r.year===lastYear&&!cutoff.startsWith(`${lastYear+1}-01-01T00:00:00`),balanceReturn,equityReturn,positive};
    });
    const full=annual.filter(x=>!x.partial);
    return {annual,positiveFullYears:full.filter(x=>x.positive).length,nonpositiveFullYears:full.filter(x=>!x.positive).length,fullYears:full.length,allFullYearsPositive:full.every(x=>x.positive),partialPositive:annual.at(-1).partial?annual.at(-1).positive:null,worstObservedReturn:Math.min(...annual.flatMap(x=>[x.balanceReturn,x.equityReturn])),maxNonpositiveStreak:maxStreak,endingBalance:prior,endingEquity:priorEquity};
  }
  const a=arm(normal),b=arm(stress);
  const riskComplete=["normalDD","stressDD","normalMC95","stressMC95","normalMargin","stressMargin"].every(k=>Number.isFinite(risk?.[k])&&risk[k]>=0);
  const riskPass=riskComplete&&risk.normalDD<60&&risk.stressDD<60&&risk.normalMC95<60&&risk.stressMC95<60&&risk.normalMargin<=50&&risk.stressMargin<=50;
  return {normal:a,stress:b,riskComplete,riskPass,allObservedPeriodsPositive:a.annual.every(x=>x.positive)&&b.annual.every(x=>x.positive),targetReached:a.endingBalance>=1e10,qualified:riskPass&&a.annual.every(x=>x.positive)&&b.annual.every(x=>x.positive)&&a.endingBalance>=1e10};
}
function selfTest(){
 const cutoff="2014-11-13T03:00:00Z",risk={normalDD:40,stressDD:45,normalMC95:55,stressMC95:59,normalMargin:50,stressMargin:48};
 const rows=[{year:2012,asOf:"2013-01-01T00:00:00Z",balance:200,equity:200},{year:2013,asOf:"2014-01-01T00:00:00Z",balance:300,equity:300},{year:2014,asOf:cutoff,balance:400,equity:400}];
 const q={normal:rows,stress:rows,firstYear:2012,lastYear:2014,cutoff,risk};
 const out=annualGrowthAudit(q),tests=[];
 const test=(n,v)=>{if(!v)throw Error(n);tests.push(n)};
 test("positive annual periods",out.allObservedPeriodsPositive&&out.normal.positiveFullYears===2);
 test("partial final year separate",out.normal.partialPositive&&out.normal.fullYears===2);
 test("risk gates and target separate",out.riskPass&&!out.targetReached&&!out.qualified);
 test("balance positive equity negative fails",!annualGrowthAudit({...q,normal:rows.map((r,i)=>i===1?{...r,equity:150}:r)}).allObservedPeriodsPositive);
 test("flat year fails",!annualGrowthAudit({...q,stress:rows.map((r,i)=>i===1?{...r,balance:200}:r)}).allObservedPeriodsPositive);
 test("strict MC boundary",!annualGrowthAudit({...q,risk:{...risk,stressMC95:60}}).riskPass);
 test("missing risk fails closed",!annualGrowthAudit({...q,risk:{}}).riskPass);
 let failed=false;try{annualGrowthAudit({...q,normal:rows.slice(1)})}catch{failed=true}test("missing year rejected",failed);
 failed=false;try{annualGrowthAudit({...q,stress:rows.map((r,i)=>i===1?{...r,asOf:"2014-01-02T00:00:00Z"}:r)})}catch{failed=true}test("boundary mismatch rejected",failed);
 return tests;
}
export {annualGrowthAudit,selfTest};

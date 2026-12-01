// Source: FULL_B1_COMPLETE_20261201.md at 2ece9d37c86440d408883c2288c6c4b5511dbea1.
// Actual annual balances and local annual DD; intrayear paths below are explicitly constructed, not observed.
const annual=[
  {
    "year": 2012,
    "end": 4421.068,
    "annualDD": 0.28618814449999996,
    "baskets": 236
  },
  {
    "year": 2013,
    "end": 76429.2115,
    "annualDD": 0.3115844899,
    "baskets": 224
  },
  {
    "year": 2014,
    "end": 367750.4935,
    "annualDD": 0.3101018193,
    "baskets": 185
  },
  {
    "year": 2015,
    "end": 728164.3145,
    "annualDD": 0.0764967797,
    "baskets": 228
  },
  {
    "year": 2016,
    "end": 985467.1285,
    "annualDD": 0.0512121026,
    "baskets": 280
  },
  {
    "year": 2017,
    "end": 1126907.8785,
    "annualDD": 0.0416239438,
    "baskets": 197
  },
  {
    "year": 2018,
    "end": 1239039.2285,
    "annualDD": 0.0472948492,
    "baskets": 291
  },
  {
    "year": 2019,
    "end": 4718805.370850431,
    "annualDD": 0.3938837219,
    "baskets": 202
  },
  {
    "year": 2020,
    "end": 27911439.425173026,
    "annualDD": 0.4721732627,
    "baskets": 167
  },
  {
    "year": 2021,
    "end": 37221690.64107631,
    "annualDD": 0.4903010459,
    "baskets": 143
  },
  {
    "year": 2022,
    "end": 256665873.14401904,
    "annualDD": 0.3528987335,
    "baskets": 130
  },
  {
    "year": 2023,
    "end": 467717921.42983377,
    "annualDD": 0.15296449150000002,
    "baskets": 122
  },
  {
    "year": 2024,
    "end": 861714890.2427611,
    "annualDD": 0.1448194661,
    "baskets": 172
  },
  {
    "year": 2025,
    "end": 1616516316.2788942,
    "annualDD": 0.2642455859,
    "baskets": 161
  },
  {
    "year": 2026,
    "end": 2889121804.3127027,
    "annualDD": 0.1495501924,
    "baskets": 108
  }
];
function annualStress(annual){
 const history=annual.filter(x=>x.year>=2020&&x.year<=2025).map(x=>({year:x.year,logReturn:Math.log(x.end/annual.find(y=>y.year===x.year-1).end),dd:x.annualDD}));
 const policies=[
  {id:"unmodified",normal:1,warning:1,reduce:2,pause:2,hard:2,recover:99},
  {id:"retention_975",normal:1,warning:.975,reduce:.20,pause:.49,hard:.50,recover:2},
  {id:"retention_95",normal:1,warning:.95,reduce:.20,pause:.40,hard:.50,recover:2},
  {id:"balanced",normal:.85,warning:.50,reduce:.18,pause:.32,hard:.50,recover:2},
  {id:"protective",normal:.60,warning:.25,reduce:.15,pause:.28,hard:.50,recover:2},
  {id:"static_50",normal:.50,warning:.50,reduce:2,pause:2,hard:2,recover:99}
 ];
 const scenarios=["annual_block_resample","edge_decay","persistent_adverse_regime","gap_65"];
 const quantile=(x,p)=>{let y=[...x].sort((a,b)=>a-b);return y[Math.max(0,Math.ceil(p*y.length)-1)]};
 let state=89622026;const rand=()=>{state=(Math.imul(state,1664525)+1013904223)>>>0;return state/4294967296};
 function run(blocks,p){
  let v=1,peak=1,dd=0,worst=0,paused=false,hard=false,good=0,scale=p.normal;
  for(const block of blocks){
   // Exposure is held fixed through a hypothetical annual block: it cannot react to hidden intrayear prices.
   // A shock is instantaneous, using the current fraction, and can exceed the hard-stop threshold.
   scale=hard||paused?0:dd>=p.reduce?p.warning:p.normal;
   let before=v;
   for(const x of block.events){
    v*=x.gap?Math.max(0,1+scale*x.ret):Math.exp(scale*x.log);
    peak=Math.max(peak,v);dd=1-v/peak;worst=Math.max(dd,worst);
    if(dd>=p.hard){hard=true;scale=0;}
    else if(dd>=p.pause){paused=true;scale=0;}
   }
   if(paused&&!hard){
    good=block.shadowLog>0&&block.shadowDD<.35?good+1:0;
    if(good>=p.recover){paused=false;good=0;}
   }
   if(!Number.isFinite(v)||v<0||v>1e100)throw Error("invalid path");
  }
  return {end:v,dd:worst,hard};
 }
 const results=[];
 for(const scenario of scenarios){
  const paths=Array.from({length:4000},()=>{
   const shockYear=Math.floor(rand()*11),adverseStart=Math.floor(rand()*8);
   return Array.from({length:11},(_,i)=>{
    const r=history[Math.floor(rand()*history.length)];
    let log=r.logReturn,dd=r.dd;
    if(scenario==="edge_decay"){log=log*.25-.15;dd=Math.min(.85,dd*1.25);}
    if(scenario==="persistent_adverse_regime"&&i>=adverseStart&&i<adverseStart+4){log=-.35-.45*rand();dd=Math.min(.85,Math.max(dd,.45)+.15*rand());}
    // A negative terminal factor can be below the historical trough; create the adverse endpoint explicitly.
    const trough=Math.log(Math.max(.01,1-dd)),events=[{log:trough},{log:log-trough}];
    if(scenario==="gap_65"&&i===shockYear)events.unshift({gap:true,ret:-.65});
    return {events,shadowLog:log,shadowDD:dd};
   });
  });
  for(const p of policies){
   const rr=paths.map(b=>run(b,p));
   results.push({scenario,policy:p.id,n:rr.length,median_multiple:quantile(rr.map(x=>x.end),.5),p05_multiple:quantile(rr.map(x=>x.end),.05),dd_p95:quantile(rr.map(x=>x.dd),.95),dd_ge60:rr.filter(x=>x.dd>=.60).length/rr.length,hard_stop:rr.filter(x=>x.hard).length/rr.length});
  }
 }
 const phaseA=annual.find(x=>x.year===2018).end;
 const prior=annual.filter(x=>x.year>=2019);const growth=prior.at(-1).end/phaseA;
 const targetFactor=1e10/prior.at(-1).end;
 return {classification:"ANNUAL_SUMMARY_CONDITIONAL_STRESS_PROXY_NOT_HISTORICAL_MONTE_CARLO",sourceYears:history.map(x=>x.year),underlyingPaths:16000,policyEvaluations:96000,yearsPerPath:11,initialCapitalMultiple:1,requiredAdditionalTerminalFactor:targetFactor,phaseBObservedMultiple:growth,requiredAnnualLogIncrement:Math.log(targetFactor)/(7+317/365),results};
}
console.log(JSON.stringify(annualStress(annual),null,2));

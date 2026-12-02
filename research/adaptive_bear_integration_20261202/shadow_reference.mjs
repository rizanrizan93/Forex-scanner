// Research-only reference; no order authority. Inputs DD and margin are fractions. Time in UTC milliseconds; r1/r2 paired net R multiples. NOT a native C# implementation.
function selectBear(input) {
  const {now,regime,gate,portfolio,settled,previous,config} = input;
  const valid = x=>typeof x==="number"&&Number.isFinite(x);
  const deny = reason=>({selected:"V4",bearMultiplier:0,shadowOnly:true,reason});
  if (!valid(now)||!gate||!valid(gate.available)||gate.available>now||now-gate.available>4*86400000) return deny("STALE_OR_FUTURE_GATE");
  if (!portfolio||![portfolio.balance,portfolio.equity,portfolio.dd,portfolio.margin].every(valid)||portfolio.balance<=0||portfolio.equity<=0||portfolio.dd<0||portfolio.margin<0) return deny("INVALID_ACCOUNT");
  if (portfolio.dd>=config.ddStop||portfolio.margin>=config.marginStop) return deny("PORTFOLIO_RISK");
  if (portfolio.lifecycle!=="GROWTH"||Math.min(portfolio.balance,portfolio.equity)<config.minGrowthEquity) return deny("SEED_UNCHANGED");
  if (["RALLY","CAPITULATION","RECOVERY","SIDEWAYS","UNKNOWN"].includes(regime)) return deny("REGIME_VETO");
  const candidates=[];
  for (const mode of ["PERSISTENT","DRAWDOWN"]) {
    if (!gate[mode.toLowerCase()]) continue;
    const eligible=settled.filter(x=>x.mode===mode&&x.symbol===input.symbol&&valid(x.closedAt)&&x.closedAt<now&&x.closedAt>=now-config.lookbackMs&&valid(x.r1)&&valid(x.r2)&&typeof x.id==="string");
    const ids=new Set(eligible.map(x=>x.id));
    if(ids.size!==eligible.length) return deny("DUPLICATE_OUTCOME");
    if(eligible.length<config.minSamples) continue;
    const r=eligible.map(x=>Math.min(x.r1,x.r2));
    const mean=r.reduce((a,b)=>a+b,0)/r.length;
    const sd=Math.sqrt(r.reduce((a,b)=>a+(b-mean)**2,0)/(r.length-1));
    const score=mean-config.stderrPenalty*sd/Math.sqrt(r.length);
    if(score>0) candidates.push({mode,score,n:r.length});
  }
  candidates.sort((a,b)=>b.score-a.score||a.mode.localeCompare(b.mode));
  if(!candidates.length) return deny("INSUFFICIENT_SETTLED_EDGE");
  let best=candidates[0];const old=candidates.find(x=>x.mode===previous?.mode);
  if(old&&valid(previous.since)&&previous.since<=now&&(now-previous.since<config.minDwellMs||best.score<old.score+config.switchPremium))best=old;
  const ddScale=Math.max(0,Math.min(1,(config.ddStop-portfolio.dd)/(config.ddStop-config.ddSoft)));
  const marginScale=Math.max(0,Math.min(1,(config.marginStop-portfolio.margin)/config.marginBuffer));
  const mult=Math.min(config.multiplier[best.mode],ddScale,marginScale);
  return {selected:best.mode,bearMultiplier:mult,shadowOnly:true,reason:"ELIGIBLE_SHADOW",score:best.score,n:best.n};
}

function classifyRegime(bars,now) {
  const unknown={regime:"UNKNOWN",available:null};
  if(!Number.isFinite(now))return unknown;
  const bs=bars.filter(b=>Number.isFinite(b.available)&&b.available<=now);
  if(bs.length<230)return unknown;
  for(let i=0;i<bs.length;i++){const b=bs[i];if(![b.close,b.high,b.low].every(Number.isFinite)||b.low<=0||b.high<b.close||b.low>b.close||(i&&b.available<=bs[i-1].available))return unknown;}
  const b=bs[bs.length-1];if(now-b.available>4*86400000)return unknown;
  const ema=n=>{let a=bs[0].close;const out=[a];for(let i=1;i<bs.length;i++){a+=(bs[i].close-a)*2/(n+1);out.push(a);}return out;};
  const e20=ema(20),e60=ema(60),e200=ema(200),i=bs.length-1;
  const ret=[];for(let j=i-19;j<=i;j++)ret.push(Math.log(bs[j].close/bs[j-1].close));
  const mean=ret.reduce((a,b)=>a+b,0)/20,sd=Math.sqrt(ret.reduce((a,b)=>a+(b-mean)**2,0)/19);
  const priorHigh=Math.max(...bs.slice(i-60,i).map(x=>x.high));
  const dd=b.close/priorHigh-1,fast=e20[i],mid=e60[i],slow=e200[i],r5=b.close/bs[i-5].close-1,r20=b.close/bs[i-20].close-1;
  const persistent=mid<slow&&b.close<slow&&slow<e200[i-30];
  let regime="SIDEWAYS";
  if(persistent&&ret[19]<-Math.max(.025,3*sd))regime="CAPITULATION";
  else if(persistent&&b.close>fast&&r5>Math.max(.01,sd*2))regime="RALLY";
  else if(persistent&&fast<mid&&r20< -Math.max(.04,sd*4))regime="ACCELERATING";
  else if(persistent)regime="PERSISTENT";
  else if(fast<mid&&b.close<mid&&dd< -Math.max(.02,sd*3))regime="EARLY";
  else if(b.close>slow&&fast>mid&&slow>e200[i-30])regime="RECOVERY";
  return {regime,available:b.available};
}

export {selectBear,classifyRegime};

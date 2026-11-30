// Node.js, no dependencies. Monthly diagnostics only.
const fs=require('node:fs');
function experiment(d) {
function run(streams,p,start,end){
 const names=Object.keys(streams[0]),m=names.length,S=streams.length;
 let b=Array(S).fill(100),pk=b.slice(),dd=Array(S).fill(0),old=Array(m).fill(0),hold=0,active=[],changes=0,st=0,guard=false,history=[],annual={},weights=[],rets=[];
 for(let t=start;t<end;t++){
  let scores=names.map(n=>{
   let ss=streams.map(x=>{let a=x[n].slice(Math.max(start,t-p.look),t).map(Math.log1p);let k=a.length+p.shrink,mu=a.reduce((s,v)=>s+v,0)/k,down=Math.sqrt(a.reduce((s,v)=>s+Math.min(0,v)**2,0)/k);return mu-p.pen*down;});
   return Math.min(...ss);
  });
  let worst=Math.max(...b.map((x,i)=>1-x/pk[i]));
  if(guard&&worst<=p.guard*.6)guard=false;else if(!guard&&worst>=p.guard)guard=true;
  let rank=names.map((_,j)=>j).sort((a,b)=>scores[b]-scores[a]||a-b);
  let sel;
  if(t-start<p.warm)sel=names.map((_,j)=>j);
  else {
    let target=rank.filter(j=>scores[j]>p.floor).slice(0,p.top);
    let keep=active.filter(j=>scores[j]>p.floor-p.hysteresis);
    sel=hold<p.dwell&&keep.length?keep:target;
    if(hold>=p.dwell&&keep.length&&target.length&&scores[target[0]]-scores[keep[0]]<p.hysteresis)sel=keep.slice(0,p.top);
  }
  let key=sel.slice().sort((a,b)=>a-b).join(","),prev=active.slice().sort((a,b)=>a-b).join(",");
  if(key!==prev){if(t>start)changes++;hold=0;}else hold++;
  active=sel;
  let w=names.map((_,j)=>sel.includes(j)?(guard?p.factor:1)/sel.length:0);
  let turn=w.reduce((s,v,j)=>s+Math.abs(v-old[j]),0)+Math.abs(w.reduce((a,c)=>a+c,0)-old.reduce((a,c)=>a+c,0));
  let fee=p.fee*turn/2;
  let rr=streams.map(x=>w.reduce((s,v,j)=>s+v*x[names[j]][t],0)-fee);
  for(let i=0;i<S;i++){b[i]*=1+rr[i];pk[i]=Math.max(pk[i],b[i]);dd[i]=Math.max(dd[i],1-b[i]/pk[i]);}
  if(!sel.length)st++;
  old=w;weights.push(w);rets.push(rr);history.push(b.slice());annual[2012+Math.floor(t/12)]=b.slice();
 }
 return{b,dd,changes,cashMonths:st,annual,history,weights,rets};
}
function compact(x){return {b:x.b,dd:x.dd,changes:x.changes,cashMonths:x.cashMonths,annual:x.annual}}
function grid(streams,start,split,end){
 let rows=[];
 for(let look of [3,6,9,12,18,24])for(let pen of [0,.25,.5,1])for(let top of [1,2,3])for(let floor of [-.02,0,.01])for(let hysteresis of [0,.01,.025])for(let dwell of [0,2])for(let guard of [.2,.3,.4])for(let factor of [.35,.7]){
 let p={look,pen,top,floor,hysteresis,dwell,guard,factor,shrink:6,warm:6,fee:.001};
 let x=run(streams,p,start,split),score=Math.min(...x.b.map(b=>Math.log(b/100))),maxdd=Math.max(...x.dd);rows.push({p,score,maxdd,b:x.b});
 }
 let eligible=rows.filter(x=>x.maxdd<=.4).sort((a,b)=>b.score-a.score||a.maxdd-b.maxdd);
 let chosen=eligible[0]??null;
 let chosen50=rows.filter(x=>x.maxdd<=.5).sort((a,b)=>b.score-a.score||a.maxdd-b.maxdd)[0]??null;
 const report=c=>{if(!c)return null;let a=run(streams,c.p,start,split),f=run(streams,c.p,start,end),prefix=JSON.stringify(a.weights)===JSON.stringify(f.weights.slice(0,split-start))&&JSON.stringify(a.history)===JSON.stringify(f.history.slice(0,split-start));return {...c,continuous:compact(f),test_growth:f.b.map((v,i)=>v/a.b[i]),prefix_exact:prefix,weights:f.weights,returns:f.rets}};
 let names=Object.keys(streams[0]),bench=Object.fromEntries(names.map(n=>[n,streams.map(s=>{let a=100,pk=100,dd=0;for(let i=start;i<end;i++){a*=1+s[n][i];pk=Math.max(pk,a);dd=Math.max(dd,1-a/pk);}return{ending:a,dd}})]));
 return{tested:rows.length,eligible40:eligible.length,eligible50:rows.filter(x=>x.maxdd<=.5).length,chosen:report(chosen),sensitivity50:report(chosen50),bench,topTraining:eligible.slice(0,20)};
}
function bootstrap(streams,p,start,end,seed=20261130){
 const names=Object.keys(streams[0]),n=end-start;let out=[];
 function rng(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 for(let block of [3,6,12]){let all=[];for(let k=0;k<1000;k++){let idx=[];while(idx.length<n){let i=Math.floor(rng()*n);for(let j=0;j<block&&idx.length<n;j++)idx.push(start+(i+j)%n)}let s=streams.map(a=>Object.fromEntries(names.map(name=>[name,idx.map(i=>a[name][i])])));all.push(run(s,p,0,n));}
 const q=(a,x)=>a.sort((a,b)=>a-b)[Math.floor((a.length-1)*x)];
 out.push({block,paths:1000,scenarios:streams.map((_,i)=>({end_p05:q(all.map(a=>a.b[i]),.05),end_p50:q(all.map(a=>a.b[i]),.5),dd_p95:q(all.map(a=>a.dd[i]),.95),dd_ge60:all.filter(a=>a.dd[i]>=.6).length/1000,loss:all.filter(a=>a.b[i]<100).length/1000}))});
 }return out;
}
let phase=grid(d.phase,0,48,84),full=grid([d.full],84,132,179);
if(phase.chosen)phase.mc=bootstrap(d.phase,phase.chosen.p,0,84);
if(full.chosen)full.mc=bootstrap([d.full],full.chosen.p,84,179,20261131);
return {classification:"MONTHLY_REALIZED_RETURN_SLEEVE_PROXY_NOT_NATIVE",notes:["Same selected weights across both phase cost scenarios using only prior shadow returns.","Extra turnover charge 0.1% of one-way portfolio turnover, not broker simulation.","Portfolio mixes normalized realized returns from distinct path-dependent wallets; not a shared-wallet order replay.","Pool already retrospectively selected; no independent OOS.","Full pool only cost1; no 7941 monthly ledger in source. Full run starts Jan 2019 at $100 diagnostically."],phase,full};
}
const d=JSON.parse(fs.readFileSync(process.argv[2]||'../causal_router_diagnostics_20261130/archived_monthly_returns.json','utf8'));console.log(JSON.stringify(experiment(d),null,2));

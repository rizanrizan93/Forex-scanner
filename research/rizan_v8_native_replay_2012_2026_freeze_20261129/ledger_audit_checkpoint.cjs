const fs = require('node:fs');
const path = require('node:path');
function audit(csv, expected) {
 const start=Date.parse("2012-01-01T00:00:00Z"),end=Date.parse("2026-11-13T00:00:00Z"), n=Math.round((end-start)/86400000)+1;
 const rows=csv.trim().split(/\r?\n/).slice(1).map(l=>{const a=l.split(",");return {entry:Date.parse(a[0]),exit:Date.parse(a[1]),sym:a[2],pnl:Number(a[3]),after:Number(a[4]),filled:Number(a[6])}});
 if(rows.some(r=>!Number.isFinite(r.pnl)||!Number.isFinite(r.exit)||!Number.isFinite(r.entry)))throw Error("invalid row");
 const filled=rows.filter(r=>r.filled>0), days=new Float64Array(n), symbols={}, months=Array(179).fill(0);
 let badTime=0, outOfRange=0, early=0, earlyPnl=0, sum=0;
 for(const r of rows){if(r.exit<r.entry)badTime++;const idx=Math.floor((r.exit-start)/86400000); if(idx<0||idx>=n){outOfRange++;continue;}days[idx]+=r.pnl;sum+=r.pnl;if(r.exit<Date.parse("2019-01-01T00:00:00Z"))earlyPnl+=r.pnl;}
 for(const r of filled){let dt=new Date(r.entry+7*3600000),m=(dt.getUTCFullYear()-2012)*12+dt.getUTCMonth();if(m>=0&&m<179)months[m]++; if(m<84)early++;symbols[r.sym]=(symbols[r.sym]||0)+1;}
 let b=100,p=100,dd=0;const log=new Float64Array(n);for(let i=0;i<n;i++){const next=b+days[i];if(next<=0||b<=0)throw Error("nonpositive daily balance");log[i]=Math.log(next/b);b=next;p=Math.max(p,b);dd=Math.max(dd,1-b/p);}
 const mc=[];for(const block of [20,60]){let state=(20261129+block)>>>0;const rand=()=>{state=(Math.imul(1664525,state)+1013904223)>>>0;return state/4294967296;};let ends=[],dds=[];for(let j=0;j<1000;j++){let x=0,peak=0,worst=0;for(let i=0;i<n;){let k=Math.floor(rand()*n);for(let t=0;t<block&&i<n;t++,i++){x+=log[(k+t)%n];peak=Math.max(peak,x);worst=Math.max(worst,peak-x);}}ends.push(100*Math.exp(x));dds.push(100*(1-Math.exp(-worst)));}const q=(arr)=>{let a=arr.slice().sort((x,y)=>x-y);return [.05,.5,.95].map(f=>{let i=(a.length-1)*f,k=Math.floor(i);return a[k]+(a[Math.ceil(i)]-a[k])*(i-k);});};mc.push({blockDays:block,paths:1000,endingP05P50P95:q(ends),dailyClosedProxyDDP05P50P95:q(dds),dailyClosedProxyDDAtLeast60Pct:dds.filter(x=>x>=60).length/10});}
 return {rows:rows.length,filledBaskets:filled.length,expectedBaskets:expected.basketCount,earlyBaskets:early,earlyClosedBalance:100+earlyPnl,lateBaskets:filled.length-early,monthlyAverage:filled.length/179,monthlyShortfall:2685-filled.length,monthsAtLeast15:months.filter(x=>x>=15).length,zeroMonths:months.filter(x=>x===0).length,symbols,badTime,outOfRange,cashResidual:100+sum-expected.balance,endingBalance:b,dailyClosedProxyDDPct:100*dd,archivedFloatingDDPct:expected.floatingDD,mc};
}
const root = process.argv[2] || '.';
const lock = JSON.parse(fs.readFileSync(path.join(root,'FREEZE_LOCK.json'),'utf8'));
const names = ["V8_CONTROL_EXTENDED_2012_B_cost1","V8_EUR_SEED_2012_B_cost1","V8_EUR_SEED_2012_B_cost2"];
console.log(JSON.stringify(names.map((name,i)=>({name,...audit(fs.readFileSync(path.join(root,'receipts',name+'_baskets.csv'),'utf8'),lock.runs[i])})),null,2));

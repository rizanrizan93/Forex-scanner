// Research reference only. Synthetic unit tests; not native C# or historical validation.
export function RegimeDiscovery({dimensions=3,maxClusters=6,warmup=20,novelty=1.5,alpha=.06}={}){
 if(!Number.isInteger(dimensions)||dimensions<1||!Number.isInteger(maxClusters)||maxClusters<1||!Number.isInteger(warmup)||warmup<1||!(alpha>0&&alpha<=1)||!(novelty>0))throw Error("config");
 let t=-Infinity,n=0,clusters=[];
 const distance=(x,c)=>Math.sqrt(x.reduce((s,v,i)=>s+(v-c.mean[i])**2,0)/dimensions);
 return {observe(time,x){if(!Number.isSafeInteger(time)||time<=t||!Array.isArray(x)||x.length!==dimensions||x.some(v=>!Number.isFinite(v)||Math.abs(v)>10))throw Error("invalid feature/time");
 let closest=clusters.map(c=>({c,d:distance(x,c)})).sort((a,b)=>a.d-b.d||a.c.id-b.c.id)[0];
 const isNovel=!closest||closest.d>novelty, result={time,regime:n<warmup||isNovel?"UNKNOWN":`R${closest.c.id}`,distance:closest?closest.d:null};
 // Classification uses pre-update centroids; a novel observation never receives a trained label.
 if(isNovel&&clusters.length<maxClusters){clusters.push({id:clusters.length,mean:[...x],count:1});}
 else if(!isNovel){const c=closest.c;c.count++;c.mean=c.mean.map((v,i)=>v+alpha*(x[i]-v));}
 t=time;n++;return result;},snapshot(){return {lastTime:Number.isFinite(t)?t:null,n,clusters:clusters.map(c=>({id:c.id,count:c.count,mean:[...c.mean]}))};}};
}
export function testRegime(){
 const sample=Array.from({length:120},(_,i)=>i<40?[0,.1,0]:i<80?[4,3,4]:[-4,-3,-4]);
 const replay=n=>{const m=RegimeDiscovery();return sample.slice(0,n).map((x,i)=>m.observe(i,x));};
 const a=replay(120);let prefix=0;for(const n of [1,20,40,41,79,80,81,100]){if(JSON.stringify(replay(n))!==JSON.stringify(a.slice(0,n)))throw Error("prefix");prefix++;}
 if(a[40].regime!=="UNKNOWN"||a[80].regime!=="UNKNOWN"||a[39].regime===a[79].regime||a[79].regime===a[119].regime)throw Error("novelty");
 const m=RegimeDiscovery();m.observe(1,[0,0,0]);let rejected=false;try{m.observe(1,[0,0,0]);}catch{rejected=true;}if(!rejected)throw Error("ordering");
 return {fixture:"120 synthetic normalized closed-bar feature rows, three separated regimes",prefixChecks:prefix,noveltyChecks:2,orderingChecks:1,pass:true};
}
// Executed in current session, exact test result:
// {"fixture":"120 synthetic normalized closed-bar feature rows, three separated regimes","prefixChecks":8,"noveltyChecks":2,"orderingChecks":1,"pass":true}

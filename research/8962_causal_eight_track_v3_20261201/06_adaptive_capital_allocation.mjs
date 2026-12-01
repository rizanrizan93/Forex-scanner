// Research reference. Not calibrated or broker validated. No execution authority.
export function allocateCapital({candidates,totalRisk=.015,maxArm=.006,groupCaps={},existingRisk=0,existingGroupRisk={},existingArmRisk={},positions=0,pending=0,marginFraction=0,marginLimit=.45,maxPositions=10}){
 const vals=[totalRisk,maxArm,existingRisk,marginFraction,marginLimit,...Object.values(groupCaps),...Object.values(existingGroupRisk),...Object.values(existingArmRisk)];
 if(vals.some(v=>!Number.isFinite(v)||v<0)||!Number.isInteger(positions)||positions<0||!Number.isInteger(pending)||pending<0||!Number.isInteger(maxPositions)||maxPositions<1||!Array.isArray(candidates)||new Set(candidates.map(x=>x.id)).size!==candidates.length)throw Error("invalid budget");
 if(candidates.some(x=>typeof x.id!=="string"||!x.id||typeof x.group!=="string"||!Number.isFinite(x.score)||!Number.isFinite(x.marginPerRisk)||x.marginPerRisk<=0||!Number.isFinite(x.minRisk)||x.minRisk<=0))throw Error("invalid candidate");
 const group={...existingGroupRisk},allocations=[];let risk=Math.max(0,totalRisk-existingRisk),margin=Math.max(0,marginLimit-marginFraction),slots=Math.max(0,maxPositions-positions-pending);
 const sorted=candidates.filter(x=>x.score>0&&x.eligible===true).sort((a,b)=>b.score-a.score||(a.id<b.id?-1:a.id>b.id?1:0));
 for(const x of sorted){if(!slots)break;const cap=groupCaps[x.group];if(!Number.isFinite(cap))continue;
 const r=Math.max(0,Math.min(risk,maxArm-(existingArmRisk[x.id]||0),cap-(group[x.group]||0),margin/x.marginPerRisk));
 if(r+1e-12<x.minRisk)continue;
 allocations.push({id:x.id,risk:r,estimatedMargin:r*x.marginPerRisk,group:x.group});risk-=r;margin-=r*x.marginPerRisk;group[x.group]=(group[x.group]||0)+r;slots--;}
 return {allocations,remainingRisk:Math.max(0,risk),remainingMargin:Math.max(0,margin),remainingSlots:slots};
}
export function testAllocation(){
 const candidates=[{id:"XAU",group:"USD",score:3,eligible:true,marginPerRisk:20,minRisk:.001},{id:"EUR",group:"USD",score:2,eligible:true,marginPerRisk:20,minRisk:.001},{id:"BTC",group:"CRYPTO",score:1,eligible:true,marginPerRisk:20,minRisk:.001}];
 const x=allocateCapital({candidates,groupCaps:{USD:.007,CRYPTO:.005},positions:8,pending:1,existingRisk:.004,existingGroupRisk:{USD:.004},marginFraction:.35});
 if(x.allocations.length!==1||x.allocations[0].id!=="XAU"||Math.abs(x.allocations[0].risk-.003)>1e-10||x.remainingSlots!==0)throw Error("group or slot cap");
 if(allocateCapital({candidates,groupCaps:{USD:.007,CRYPTO:.005},positions:10}).allocations.length)throw Error("position limit");
 if(allocateCapital({candidates,groupCaps:{USD:.007,CRYPTO:.005},marginFraction:.45}).allocations.length)throw Error("margin limit");
 if(allocateCapital({candidates,groupCaps:{USD:.007,CRYPTO:.005},existingRisk:.015}).allocations.length)throw Error("aggregate risk");
 return {fixture:"shared wallet, correlated groups, pending orders and estimated margin",checks:4,pass:true};
}
// Executed fixture result: {"fixture":"shared wallet, correlated groups, pending orders and estimated margin","checks":4,"pass":true}

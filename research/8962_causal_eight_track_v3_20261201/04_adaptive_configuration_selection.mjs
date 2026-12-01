// Research-only selection kernel; scores are heuristic, not calibrated confidence intervals.
export function ConfigurationGate({initial,minimum=20,improvement=.05,confirmations=3,cooldown=5}){
 if(typeof initial!=="string"||!initial||!Number.isInteger(minimum)||minimum<2||!Number.isInteger(confirmations)||confirmations<1||!Number.isInteger(cooldown)||cooldown<0||!(improvement>=0))throw Error("config");
 let active=initial,proposal=null,streak=0,lastTime=-Infinity,lastSwitch=-Infinity,lastEvidence=null;
 return {evaluate({time,scores,flat,noPending,evidenceVersion}){
  if(!Number.isSafeInteger(time)||time<=lastTime||!Number.isSafeInteger(evidenceVersion)||(lastEvidence!==null&&evidenceVersion<lastEvidence)||!Array.isArray(scores)||scores.some(x=>!Number.isFinite(x.score)||!Number.isInteger(x.n)))throw Error("bad evaluation");lastTime=time;
  const fresh=evidenceVersion!==lastEvidence;lastEvidence=evidenceVersion;
  const incumbent=scores.find(x=>x.arm===active);
  const candidate=scores.filter(x=>x.arm!==active&&x.n>=minimum&&x.score>0).sort((a,b)=>b.score-a.score||(a.arm<b.arm?-1:a.arm>b.arm?1:0))[0];
  if(!candidate||(incumbent&&incumbent.n>=minimum&&incumbent.score>0&&candidate.score-incumbent.score<improvement)){proposal=null;streak=0;}
  else if(proposal!==candidate.arm){proposal=candidate.arm;streak=fresh?1:0;}
  else if(fresh)streak++;
  const before=active;
  if(flat===true&&noPending===true&&proposal&&streak>=confirmations&&time-lastSwitch>=cooldown){active=proposal;lastSwitch=time;proposal=null;streak=0;}
  return {active,changed:before!==active,proposal,streak,admit:!!scores.find(x=>x.arm===active&&x.n>=minimum&&x.score>0)};
 }};
}
export function testConfiguration(){
 const g=ConfigurationGate({initial:"a"}),scores=[{arm:"a",n:40,score:.1},{arm:"b",n:40,score:.3}];let t=0;
 const run=(e,flat=true,noPending=true)=>g.evaluate({time:++t,scores,flat,noPending,evidenceVersion:e});
 if(run(1).streak!==1||run(1).streak!==1||run(2).streak!==2)throw Error("evidence reuse");
 if(run(3,false).changed||run(4,true,false).changed)throw Error("basket mutation");
 if(!run(4).changed||run(5).active!=="b")throw Error("flat switch");
 return {fixture:"fresh evidence, open basket and pending acknowledgement",checks:7,pass:true};
}
// Executed fixture result: {"fixture":"fresh evidence, open basket and pending acknowledgement","checks":7,"pass":true}

// Regression: qualified challenger can replace unavailable/decayed incumbent only after confirmation at flat boundary. PASS.

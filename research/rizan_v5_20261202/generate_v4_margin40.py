#!/usr/bin/env python3
"""Generate exact V4 MARGIN40 independent runner from frozen separate research track.
The 40% entry buffer does not certify actual observed margin.
"""
from pathlib import Path
import hashlib
P=Path(__file__).resolve().parent
s=(P/'run_v4_reopen.sh').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='7e6b2a3b3722ab3bc22fde185cf5550d4ee7ef258f5c81b7edab70f914e465c5'
s=s.replace('arm=${1:?CONTROL or DD_GUARD};cost=${2:?1 or 2}','arm=MARGIN40;cost=${1:?1 or 2}').replace('case "$arm" in CONTROL) guard=0;; DD_GUARD) guard=1;; *) exit 2;; esac','guard=0').replace('if [[ $guard == 1 ]]; then','if [[ "$arm" == MARGIN40 ]]; then').replace('export RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_ADMISSION_DD_GUARD="$guard"','export RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_ADMISSION_DD_GUARD="$guard" RESEARCH_ENTRY_MARGIN=0.40').replace('python v4_reopen_audit.py','python v4_margin40_audit.py')
anchor='if pgrep -f'
assert s.count(anchor)==1
s=s.replace(anchor,'''printf '%s  %s\\n' 1a176a9284d77920f7a08c93a8eaa5fa58be7b260d629941642e3d1ef5c2e511 "$train/v4_reopen/CONTROL_B1/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost1.json.gz" 6cfe95380e285b0a567079ae40628c6acb849f15d747c9ae834e724dd7cdbf66 "$train/v4_reopen/CONTROL_B2/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost2.json.gz" | sha256sum -c -
'''+anchor)
assert hashlib.sha256(s.encode()).hexdigest()=='871c20e8221201087ba091a73377420454b94da4110ea5205bb428ce5b2d2431'
(P/'run_v4_margin40.sh').write_text(s)
s=(P/'v4_reopen_audit.py').read_text()
assert hashlib.sha256(s.encode()).hexdigest()=='9df7d4559bf0ab731b3af4b5638d2f80b5a67d58aa3cb856ecbaecf20d919369'
s=s.replace("choices=('CONTROL','DD_GUARD')","choices=('MARGIN40',)").replace("a['DDGuard']==(arm=='DD_GUARD') and a['SlotLimit']==2147483647","not a['DDGuard'] and a['SlotLimit']==2147483647 and a['EntryMarginFraction']==.40").replace('Actual bounded native V4-style control and old DD guard isolated wallet','Actual bounded native V4-style MARGIN40 isolated wallet')
assert hashlib.sha256(s.encode()).hexdigest()=='007921beeaa0c97b185b99c24a89b631f75557cab12695048329168c6ec62cbf'
(P/'v4_margin40_audit.py').write_text(s)
print('MARGIN40_EXACT_RUNNER_AND_AUDITOR_GENERATED')

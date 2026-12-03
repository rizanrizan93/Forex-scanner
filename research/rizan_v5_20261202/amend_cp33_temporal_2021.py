"""Apply recorded 2021 fresh CP17 independent control parity amendment.
Run after generate_cp33_temporal_2021.py. The original CP31 raw mismatch is preserved.
"""
from pathlib import Path
p=Path('run_cp33_temporal_2021.sh');s=p.read_text().replace('a9090bcc08d1fefc3018c04e70d789faf49900f7097efd734afe897953dc1451','a7367ec4a77878e8f4caa8462bb931f9ab1fa6b16a5d3af8a1849d655c59d95e').replace('cfa8412a0979ad070d6ef8eb5a6151857b01bc3afcbf6a723924abd8674de036','bb54f3766c5886ac950449a87b14fdcb29b3bbc0e7b6acd9312340aa82035d7a');p.write_text(s)
p=Path('cp33_temporal_2021_audit.py');s=p.read_text().replace('a9090bcc08d1fefc3018c04e70d789faf49900f7097efd734afe897953dc1451','a7367ec4a77878e8f4caa8462bb931f9ab1fa6b16a5d3af8a1849d655c59d95e').replace('cfa8412a0979ad070d6ef8eb5a6151857b01bc3afcbf6a723924abd8674de036','bb54f3766c5886ac950449a87b14fdcb29b3bbc0e7b6acd9312340aa82035d7a')
a=s.index(' out={};new_paths=0');b=s.index('  r=np.diff',a);e=s.index(' freq=',b)
mc='\n'.join(l[1:] if l.startswith(' ') else l for l in s[b:e].splitlines())+'\n'
s=s[:a]+''' out={};new_paths=0
 if arm=='CONTROL':
  ref=P/'growth_temporal_2021/reference'/f'CONTROL_B{cost}'
  assert (ref/'exit_code').read_text().strip()=='0' and sha(p)==sha(ref/p.name)==PIN[cost] and p.read_bytes()==(ref/p.name).read_bytes()
  g0=json.loads((ref/'receipt.json.v5_gate.json').read_text());assert {k:v for k,v in g.items() if not k.startswith(('adaptive','cp33Dynamic'))}==g0
  expected={1:(1981279.7127854524,20.51080465812549,26.475815013103176,145),2:(1758103.5277506397,20.381479988240486,26.71663604517718,144)}[cost]
  assert (s['EndingBalance'],s['MaxEquityDDPct'],s['MaxObservedMarginPct'],s['AcceptedBaskets'])==expected
'''+mc+s[e:]
p.write_text(s)

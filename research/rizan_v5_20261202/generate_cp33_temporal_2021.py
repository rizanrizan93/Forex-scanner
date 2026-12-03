"""Derive the fixed 2021 temporal runner/auditor from pinned 2020 dynamic source.
No strategy change; all active 2021 arms must follow exact paired 2021 control.
"""
from pathlib import Path
p=Path('run_cp33_dynamic_train.sh').read_text().replace('growth_train_2020','growth_temporal_2021').replace('dynamic_runs','runs').replace('2020 2020','2021 2021').replace('cp33_dynamic_train_audit.py','cp33_temporal_2021_audit.py').replace('0x60000000','0x80000000')
for a,b in [('bb95e0e950a7e04c3a1680de28335e2a55a3b8239dfc13bcb9e53afdca0533b7','5d4904d01157f3e002fb201f277a5cf7351bab825262a6781094719341930735'),('83ae369c601a5828b8c61f4ce6c3b963e61aa9ccc467001d2ccec2aeafa85581','93e766d1bb5d18929eb793f3a8af85c6c5df6563403acb421dabcec199380826'),('7721c3ba7bf628ace7cb475bd34d33e7fe989a636922a1827cb4c11884678c84','c6f8eed8dd0f9ad1b7d8f6cbbdd7a1fddd3d66f283d1f93ecb77179702e8948c'),('86254cba0549eabdf7f9e69070ec48a2a7640898845b92d110914782478e9ff5','98cfaee1d024020c2eb12c0754f25fdbd0f8533023d0adfc10a08bb48ca86a89')]:p=p.replace(a,b)
a=p.index('# All ten full');b=p.index('for v in ${!RESEARCH_@}',a)
p=p[:a]+'''if [[ "$arm" != CONTROL ]]; then
 for n in 1 2; do
  d="$train/runs/CONTROL_B$n"; [[ $(cat "$d/exit_code") == 0 ]];test -s "$d/audit.json"
  if [[ $n == 1 ]];then h=a9090bcc08d1fefc3018c04e70d789faf49900f7097efd734afe897953dc1451;else h=cfa8412a0979ad070d6ef8eb5a6151857b01bc3afcbf6a723924abd8674de036;fi
  printf '%s  %s\\n' "$h" "$d/INCUMBENT_SHADOW_OVERLAY_FULL_B_cost$n.json.gz" | sha256sum -c -
 done
fi
'''+p[b:];Path('run_cp33_temporal_2021.sh').write_text(p)
p=Path('cp33_dynamic_train_audit.py').read_text().replace('growth_train_2020/dynamic_runs','growth_temporal_2021/runs').replace('9c71799579a926bca56410cf59fb1c372f798a9c9300874d33cabe63fb7868e9','a9090bcc08d1fefc3018c04e70d789faf49900f7097efd734afe897953dc1451').replace('41cae10d0eaf404a378c809ec3f8113e5e8bf5aa38e3f3b15a115c307ccf80a1','cfa8412a0979ad070d6ef8eb5a6151857b01bc3afcbf6a723924abd8674de036').replace('MC={1:33.225959953975234,2:35.22699849949471}','MC={1:33.4280585011041,2:35.37574441861303}').replace("c['LastYear']==2020","c['LastYear']==2021").replace('2020-12-31T21:59:00Z','2021-12-31T21:59:00Z')
a=p.index("  ref=P/'growth_train_2020/diagnostic'"); b=p.index('\n else:',a);p=p[:a]+"  assert sha(p)==PIN[cost];worst=MC[cost]"+p[b:];p=p.replace('Actual isolated 2020 dynamic symbol factor','Actual isolated 2021 temporal dynamic symbol fixed reference, not new selected winner');Path('cp33_temporal_2021_audit.py').write_text(p)

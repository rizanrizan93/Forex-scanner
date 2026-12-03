#!/usr/bin/env bash
# Actual physical feature prefix comparison; no financial replay.
set -euo pipefail
cd "${RIZAN_RESEARCH_ROOT:-$(pwd)}";root=$PWD;train="$root/growth_train_2020";prefix="$train/v4r02_prefix"
(cd runtime_v4r02 && sha256sum -c SHA256SUMS >/dev/null)
for v in ${!RESEARCH_@}; do unset "$v";done
unset BTC_SIGNAL_CACHE SEED_DATA
export MACRO_DATA="$root/macro_off.json" RESEARCH_CONFIGS="$train/profile.json"
export RESEARCH_PATH=B RESEARCH_COST=2 DOTNET_GCHeapHardLimit=0x40000000 DOTNET_gcServer=0 DOTNET_PROCESSOR_COUNT=1
export RESEARCH_BTC_H4_COMPRESS32=1 RESEARCH_XAU_H2_COMPRESS32=1 RESEARCH_XAU_H4_SWEEP16=1 RESEARCH_XAU_H4_TREND24=1 RESEARCH_SHADOW_ROUTER=1 RESEARCH_V3_SHADOW_AUDIT=0
export RESEARCH_V5_DIAG_INITIAL=1000000 RESEARCH_V4R_VOLATILITY=CONTROL RESEARCH_V4R_VOL_EXPORT_ONLY=1
for arm in full prefix; do
 if [[ "$arm" == full ]]; then data="$train";else data="$prefix";fi
 export BTC_INPUT="$data/BTCUSD_M1.csv"
 mkdir "$prefix/$arm"
 "$root/runtime_v4r02/NovemberReplay" "$data/xau_2012_2026.csv" "$data/eur_2012_2026.csv" "$prefix/$arm/receipt.json" research 2020 2020 > "$prefix/$arm/native.log" 2>&1
 test -s "$prefix/$arm/receipt.json.v4r02_volatility.json"
 echo 0 > "$prefix/$arm/exit_code"
done
python - <<'PY'
from pathlib import Path
import hashlib,json,datetime
p=Path('growth_train_2020/v4r02_prefix');q=p/'full/receipt.json.v4r02_volatility.json';r=p/'prefix/receipt.json.v4r02_volatility.json';full=json.loads(q.read_text());prefix=json.loads(r.read_text());cut='2020-07-01T00:00:00Z';counts={}
for symbol in ('XAUUSD','EURUSD','BTCUSD'):
 a=[x for x in full[symbol] if x['Available']<cut];b=prefix[symbol];assert a==b,(symbol,len(a),len(b));assert len(b)>0 and all(x['Available']<cut for x in b)
 counts[symbol]={'full':len(full[symbol]),'prefix':len(b),'identical':True,'last':b[-1]['Available']}
def sha(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
z={'classification':'Actual native feature export on physical full 2020 and strict pre-Jul2020 M1 prefixes. Compare Available<cutoff; last partial day excluded. No financial prefix or independent OOS claim.','cutoff_exclusive':cut,'counts':counts,'full_sha256':sha(q),'prefix_sha256':sha(r),'inputs':json.loads((p/'input_audit.json').read_text())}
(p/'feature_prefix_audit.json').write_text(json.dumps(z,indent=2)+'\n');print(json.dumps(z,indent=2))
PY

"""Research-only cache identity verifier. Run before native tape generation.
Creates an identity receipt only for an empty cache directory; rejects stale/unbound
cache, changed inputs, runtime or environment. Does not alter trading decisions."""
import argparse,hashlib,json,os
from pathlib import Path
def digest(p):
 with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def guard(cache,inputs,runtime,profile,seed,market):
 cache.mkdir(parents=True,exist_ok=True)
 paths=[runtime,profile,*sorted(inputs.glob('*.csv')),*sorted(seed.glob('*.bin')),*sorted(market.glob('*.csv'))]
 if len(list(inputs.glob('*.csv')))!=3:raise ValueError('THREE_INPUT_FEEDS_REQUIRED')
 ident={"files":{str(p.resolve()):digest(p) for p in paths},"generator_flags":{k:v for k,v in sorted(os.environ.items()) if k.startswith("RESEARCH_") or k in ("BTC_INPUT","BTC_SIGNAL_CACHE","BTC_SEVEN_DAY","SEED_DATA","MACRO_DATA")}}
 manifest=cache/"native_input_identity.json";tapes=list(cache.glob("fresh_*_tape.json"))
 if manifest.exists():
  if json.loads(manifest.read_text())!=ident:raise ValueError("STALE_CACHE_IDENTITY")
 elif tapes:raise ValueError("UNBOUND_NATIVE_TAPE_CACHE")
 else:manifest.write_text(json.dumps(ident,indent=2,sort_keys=True)+"\n")
 return ident
if __name__=="__main__":
 p=argparse.ArgumentParser()
 for x in ("cache","inputs","runtime","profile","seed","market"):p.add_argument("--"+x,type=Path,required=True)
 a=p.parse_args();print(json.dumps(guard(a.cache,a.inputs,a.runtime,a.profile,a.seed,a.market),indent=2))

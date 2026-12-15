# CP220F4C input recovery for the 2023 pilot

The input blocker in [F4C handoff](https://github.com/rizanrizan93/Forex-scanner/blob/3419a49a40d993e68b90ca21f66e4ff87be6726c/research/cp212_multi_expert/CP220F4C_START_HERE_20261215.md) is resolved in the audit workspace for the six-reference parity gate. The existing corrected CP136A files were matched against their full canonical hashes (XAU `be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e`, EUR `e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865`). Selected original CSV row bytes from Jan 1 2020 through the locked cutoff; no substitute feeds and no timestamp reserialization. Daily/seed/profile files reused, never regenerated.

```json
{
  "xau.csv": {
    "rows": 2354031,
    "sha256": "71f1b926e217c7b4c88bee6dfe942ea9019aff83696b03c2aea225e656b0df2c",
    "bytes": 187669861
  },
  "eur.csv": {
    "rows": 2467828,
    "sha256": "85562b87aac7eeca4b26e651db97abd6e1bc76f819527845019ac35b6941a6e2",
    "bytes": 142018026
  },
  "btc.csv": {
    "rows": 3562380,
    "sha256": "e03431adc12dd66374cb75ce6ced0589e6bd546d4d13a3d635336f80cf6e472c",
    "bytes": 285072906
  },
  "market/market_daily.csv": {
    "sha256": "ac81b64f4c07defe991cc66ad2c69027bf5f5e0cb2c539ac765475bb80036b0e",
    "bytes": 225286
  },
  "seed/base40057_symbol0.bin": {
    "sha256": "28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875",
    "bytes": 176960
  },
  "seed/base40057_symbol1.bin": {
    "sha256": "9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28",
    "bytes": 127760
  },
  "original_cp136a.json": {
    "sha256": "00cf0a1c12a2c0becab7420066f72f15c451cf17e892e486c9bcdac500b60276",
    "bytes": 5439
  }
}
```

Unmodified F4C `prepare_f4_2023_plan.py` passed with 36 arms. Plan SHA-256 `68f32855c0b62e6ed3301b27ba4b9a7c8cc39986f089533dcd86df26df87feab`. The parity-only plan (same inputs/options, only primary $100 cohort) is `7c4c177d38394beb09ce5b138921dfb97c303911a946822c6b652de2c3675009`. Original F4C artifact 16903721619 ZIP and DLL match the handoff; all 187 runtime files pass the embedded manifest. The original F3 2023 shadow book remains an input for the later original-book ablation, not for the initial six-reference parity check. Neither this input recovery nor the plan is a P&L result.

If only raw settlement ZIP is available, the earlier CP136A preparation recipe interprets raw wall-clock values as Europe/London then converts to UTC, raising on ambiguous/nonexistent times. XAU spread, roll and buy/sell flags are aligned as-of using the last original timestamp at or before each corrected timestamp (not realigned by row index); missing first spread uses 0.26 and other missing first values zero. This wake reused the verified canonical files, not a new run of that raw conversion. Validate full-file hashes before applying the byte-preserving prefix. No data, ledger, binary, or private path is in this checkpoint. Preserve [completed F3](https://github.com/rizanrizan93/Forex-scanner/tree/8dd14e536db599d34422854508d26553f61523db/research/cp212_multi_expert/CP220F3_FINAL_20261215). Do not rerun F3 rolling or continuous merely to restore context.

## Reproduce prefix from authorized canonical copies

Pass the digest map above with this shape: `{"xau.csv":"…","eur.csv":"…","btc.csv":"…","market/market_daily.csv":"…","seed/base40057_symbol0.bin":"…","seed/base40057_symbol1.bin":"…","original_cp136a.json":"…"}`. Use a new private output directory with at least 620 MB available.

```python
import argparse, hashlib, json, shutil
from pathlib import Path
def sha(p):
    with p.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()
START=b'2020-01-01 00:00:00'
END=b'2026-10-09 20:59:00'
def prefix(src,out,expected):
    tmp=out.with_suffix('.part')
    n=0
    h=hashlib.sha256()
    with src.open('rb') as f, tmp.open('xb') as g:
        header=f.readline()
        if not header.startswith(b'timestamp,'):
            raise ValueError('invalid header')
        g.write(header); h.update(header)
        for line in f:
            t=line[:19]
            if t<START: continue
            if t>=END: break
            g.write(line); h.update(line); n+=1
    # BTC baseline has the terminal minute inclusive; accept it only if the known digest matches.
    if h.hexdigest()!=expected and t==END:
        gj=h.copy();gj.update(line)
        if gj.hexdigest()==expected:
            with tmp.open('ab') as g:g.write(line)
            h=gj;n+=1
    if h.hexdigest()!=expected or not n:
        tmp.unlink()
        raise ValueError('prefix hash mismatch: '+out.name+' '+h.hexdigest())
    tmp.rename(out)
    return n
def main(a):
    a.out.mkdir()
    files={}
    for name in ('xau','eur','btc'):
        fn=name+'.csv';target=a.out/fn; expected=a.locks[fn]
        files[fn]={'rows':prefix(getattr(a,name),target,expected),'sha256':expected,'bytes':target.stat().st_size}
    for fn,source in [('market/market_daily.csv',a.daily),('seed/base40057_symbol0.bin',a.seed0),('seed/base40057_symbol1.bin',a.seed1),('original_cp136a.json',a.profile)]:
        expected=a.locks[fn]
        if sha(source)!=expected: raise ValueError('input hash mismatch '+fn)
        dest=a.out/fn;dest.parent.mkdir(exist_ok=True);shutil.copyfile(source,dest)
        if sha(dest)!=expected:raise ValueError('copy hash mismatch '+fn)
        files[fn]={'sha256':expected,'bytes':dest.stat().st_size}
    print(json.dumps(files,indent=2))
if __name__=='__main__':
    p=argparse.ArgumentParser()
    for name in ('xau','eur','btc','daily','seed0','seed1','profile','out'):
        p.add_argument('--'+name,type=Path,required=True)
    p.add_argument('--locks',type=json.loads,required=True)
    main(p.parse_args())
```

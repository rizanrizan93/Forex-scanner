#!/usr/bin/env python3
"""Read-only native BTC signal-tape parity; not a financial replay."""
import argparse, hashlib, json, os, subprocess, tempfile
from pathlib import Path

DLL = {'CP187':'6d5703692de7c1458f3045ade47f29b3bd734fb7d869bc0b6e57617afc39d8f7',
       'M5':'c1b3aaf7667514974ac47b9aa1609f33d09b077c6e7c3be520c974e4935aaa98',
       'CP179':'da733f61f4676dfc38ed88ea15f9baa540da50900bb190a5c1563e4baa3f1c6d'}
INPUT = {'2019':'fb759de11772c1cf1d321f7863b660c0285367d7e3c5dfa3d36008e78dcc2915',
         '2019_2020':'3e0e5921342076b088dd491d3e53bc93f4c25e4dd9e8c5193cc5739b3845790d'}
CUTOFF = '2019-12-31T20:00:00'

def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def run(root, data, output):
    root, data, output = map(lambda x: x.resolve(), (root, data, output))
    output.mkdir(parents=True, exist_ok=False)
    result = {}; tapes = {}
    for donor, expected in DLL.items():
        runtime = root / donor
        if sha(runtime / 'NovemberReplay.dll') != expected:
            raise ValueError('runtime mismatch: ' + donor)
        # Frozen manifest validates all original runtime dependencies.
        subprocess.run(['sha256sum','-c','SHA256SUMS'], cwd=runtime, check=True, stdout=subprocess.DEVNULL)
        result[donor] = {}; tapes[donor] = {}
        for period, expected_input in INPUT.items():
            source = data / ('BTC_' + period + '.csv')
            if sha(source) != expected_input:
                raise ValueError('input mismatch: ' + period)
            dest = output / donor / period
            dest.mkdir(parents=True)
            env = {'PATH':'/usr/bin:/bin','HOME':str(dest),'LC_ALL':'C','BTC_INPUT':str(source)}
            args = [str(runtime / 'NovemberReplay'),'unused','unused',str(dest/'result'),'btc_export','2019','2020']
            with (dest/'native.log').open('w') as log:
                subprocess.run(args, cwd=dest, env=env, check=True, stdout=log, stderr=subprocess.STDOUT, timeout=180)
            f = dest/'result.btc_signals.json'
            tapes[donor][period] = json.loads(f.read_text())
            result[donor][period] = {'signals':len(tapes[donor][period]), 'sha256':sha(f)}
        prefix = [{k:v for k,v in tapes[donor][period].items() if k[:19]<=CUTOFF} for period in INPUT]
        result[donor]['prefix_equal'] = prefix[0] == prefix[1]
        result[donor]['compared_signals'] = len(prefix[0])
        if not prefix[0] or prefix[0] != prefix[1]:
            raise AssertionError('prefix mismatch: ' + donor)
    cross_equal = all(tapes[d] == tapes['CP187'] for d in DLL)
    if not cross_equal:
        raise AssertionError('base signal tape mismatch')
    return {'scope':'default BTC source tape only; no donor admission, portfolio, or order replay', 'cutoff':CUTOFF+'Z', 'results':result, 'cross_runtime_equal':cross_equal}

if __name__ == '__main__':
    p=argparse.ArgumentParser();p.add_argument('--runtime-root',type=Path,required=True);p.add_argument('--data',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();r=run(a.runtime_root,a.data,a.output);(a.output/'report.json').write_text(json.dumps(r,indent=2)+'\n');print(json.dumps(r,indent=2))

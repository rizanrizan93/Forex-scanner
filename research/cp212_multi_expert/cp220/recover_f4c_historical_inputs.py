#!/usr/bin/env python3
"""Rehydrate the original 2023 pilot inputs from three private raw archives.
Use the pinned CP136 input recovery recipe, geometry freeze and CP117 profile.
All six pilot inputs must match the archived hashes before a financial replay.
"""
import argparse
from datetime import date
from pathlib import Path
from types import ModuleType
from zipfile import ZipFile
import gzip
import hashlib
import json
import shutil
import sys

import numpy as np
import pandas as pd
from numba import njit

def configure(output, raw_dir, recipe_dir):
    global base, canonical, pilot, archives, recipe, locks
    base = output.resolve()
    canonical = base / "canonical"
    pilot = base / "pilot"
    archives = raw_dir.resolve()
    recipe = recipe_dir.resolve()
    for directory in (canonical, pilot / "market", pilot / "seed"):
        directory.mkdir(parents=True, exist_ok=True)
    locks = {
        canonical / 'xau.csv': 'be6db0585c8da7b9397904992b76ddd781723297a37f3c27c2810dbcd979fb0e',
        canonical / 'eur.csv': 'e4089744a9c2f101c3ca88eefd572a4cdf9f64f6416d33acf05d175abf4c5865',
        pilot / 'xau.csv': '71f1b926e217c7b4c88bee6dfe942ea9019aff83696b03c2aea225e656b0df2c',
        pilot / 'eur.csv': '85562b87aac7eeca4b26e651db97abd6e1bc76f819527845019ac35b6941a6e2',
        pilot / 'btc.csv': 'e03431adc12dd66374cb75ce6ced0589e6bd546d4d13a3d635336f80cf6e472c',
        pilot / 'market/market_daily.csv': 'ac81b64f4c07defe991cc66ad2c69027bf5f5e0cb2c539ac765475bb80036b0e',
        pilot / 'seed/base40057_symbol0.bin': '28c192950188a8dad1afd8fa92a79e4ca8480c2be1ff0c7985ae3aeaf0d1a875',
        pilot / 'seed/base40057_symbol1.bin': '9cb102aa76538131d6e447b26cf6d8b1c8c7c67ee6300ed138508b2de5969f28',
    }


def digest(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()
def check(path):
    actual = digest(path)
    print(path, actual, flush=True)
    if actual != locks[path]:
        raise ValueError(f'SHA256 mismatch: {path}')
def prices():
    with ZipFile(archives / 'RIZAN_REPLAY_SETTLEMENT_2016_2026_20261017.zip') as z:
        for symbol in ('xau', 'eur'):
            full = canonical / f'{symbol}.csv'
            with z.open(f'inputs/{symbol}_2012_2026.csv') as stream:
                prices = pd.read_csv(stream)
            raw = pd.to_datetime(prices.timestamp, utc=True)
            corrected = (raw.dt.tz_localize(None).dt.tz_localize(
                'Europe/London', ambiguous='raise', nonexistent='raise').dt.tz_convert('UTC'))
            assert corrected.is_monotonic_increasing and corrected.is_unique
            if symbol == 'xau':
                row = np.searchsorted(raw.astype('int64'), corrected.astype('int64'), side='right') - 1
                for col in ('spread', 'roll', 'buy_ok', 'sell_ok'):
                    values = prices[col].to_numpy()[np.maximum(row, 0)].copy()
                    values[row < 0] = .26 if col == 'spread' else 0
                    prices[col] = values
            prices.timestamp = corrected
            prices.to_csv(full, index=False)
            check(full)
            alias = canonical / f'{symbol}_2012_2026.csv'
            if not alias.is_symlink():
                alias.symlink_to(full.name)
            with full.open('rb') as src, (pilot / full.name).open('wb') as dest:
                dest.write(next(src))
                dest.writelines(line for line in src if line[:4] >= b'2020')
            check(pilot / full.name)
            if symbol == 'xau':
                daily = prices.groupby(prices.timestamp.dt.floor('D')).agg({'high':'max','close':'last'})
                target = pilot / 'market/market_daily.csv'
                with target.open('w') as dest:
                    for when, high, close in daily.itertuples():
                        ticks = (when.date() - date(1, 1, 1)).days * 864000000000
                        dest.write(f'{ticks},{high:.17g},{close:.17g}\n')
                check(target)
def bitcoin():
    archive = base / 'btc.csv.gz'
    with archive.open('wb') as dest:
        for part in (1, 2):
            with ZipFile(archives / f'RIZAN_BTC_RAW_20261113_PART_{part}.zip') as z:
                with z.open(f'BTCUSD_M1.csv.gz.part{part}') as src:
                    shutil.copyfileobj(src, dest)
    target = pilot / 'btc.csv'
    with gzip.open(archive, 'rb') as src, target.open('wb') as dest:
        dest.write(next(src))
        for line in src:
            if line[:19] > b'2026-10-09 20:59:00':
                break
            if line[:4] >= b'2020':
                dest.write(line)
    check(target)
def seeds():
    sys.path.insert(0, str(recipe))
    import cp17_source as original
    source_profile = json.loads((recipe / 'source15_profile.json').read_text())[0]['Seed']['Modules']
    cp117_profile = json.loads((recipe / 'cp117_profile.json').read_text())[0]['Seed']['Modules']
    bank = {m['Id']: m for m in cp117_profile}
    modules = {m['Id']: dict(m, **{key: bank[1000 + 10*m['Id']][key] for key in ('Sl','Tp','Hold')})
               for m in source_profile}
    shadow_text = (recipe / 'cp12a_seed.py').read_text()
    shadow_text = shadow_text[shadow_text.index('@njit(cache=True)\ndef shadow('):shadow_text.index('\ndef select(')]
    scope = {'njit': njit}
    exec(compile(shadow_text.replace('@njit(cache=True)', '@njit(cache=False)'), 'cp12a_seed.py', 'exec'), scope)
    helper = ModuleType('prepare_v9_cp17b')
    helper.definitions = lambda: (dict(DT=original.DT, mods=modules, shadow=scope['shadow'],
                                      encode=lambda m,r: 1000+10*m+r,
                                      risks=np.array([.02,.03,.04,.05,.06,.08])), None, None)
    sys.modules[helper.__name__] = helper
    import cp103_bootstrap
    support = ModuleType('restore_source15')
    support.FREEZE = str(recipe)
    support.PIN = '64f4b0a992ec99d2c441b7e804a39bff5e2e3e34'
    support.git_file = lambda p: (recipe / 'geometry_freeze.json').read_bytes()
    sys.modules[support.__name__] = support
    support2 = ModuleType('run_replay')
    support2.SIGNALS = {}
    support2.V7 = recipe
    support2.digest = digest
    support2.verify = lambda *_: None
    sys.modules[support2.__name__] = support2
    from regenerate_source15 import build
    fixed = json.loads((recipe / 'CP48_SOURCE15_FIXED_POLICY.json').read_text())['fixed_filter_flags']
    for symbol in ('xau','eur'):
        check(canonical / f'{symbol}.csv')
    tapes, _ = build(canonical, pd.Timestamp('2027-01-01', tz='UTC'), original, fixed)
    for sid, (symbol, raw) in enumerate(zip(('eur','xau'), tapes)):
        fields = ['timestamp','open','high','low'] + (['spread'] if sid else [])
        data = pd.read_csv(canonical / f'{symbol}.csv', usecols=fields, parse_dates=['timestamp'],
                           date_format='ISO8601').set_index('timestamp')
        seed, _, _ = cp103_bootstrap.choose(raw, data, sid)
        target = pilot / f'seed/base40057_symbol{sid}.bin'
        seed.tofile(target)
        check(target)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archives", type=Path, required=True)
    parser.add_argument("--recipe", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--stage", nargs="+", choices=("prices", "bitcoin", "seeds"),
                        default=("prices", "bitcoin", "seeds"))
    args = parser.parse_args()
    configure(args.output, args.archives, args.recipe)
    for stage in args.stage:
        {"prices": prices, "bitcoin": bitcoin, "seeds": seeds}[stage]()

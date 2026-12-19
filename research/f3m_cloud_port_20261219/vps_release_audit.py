"""Read only release prerequisites. Never reads credential/env files or account data."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import shutil
import subprocess

roots = [Path('/opt/rizan-f3m'), Path('/opt/rizan-cbot-bridge'),
         Path('/home/Rizanrizan/rizan-ticks'), Path('/home/Rizanrizan/Forex-scanner')]
roots += list(Path('/var/lib').glob('*rizan*'))
prices, snapshots = [], []
for root in roots:
    if not root.is_dir():
        continue
    for directory, dirs, files in os.walk(root, followlinks=False):
        depth = len(Path(directory).relative_to(root).parts)
        dirs[:] = [d for d in dirs if not d.startswith('.') and d not in {'venv', 'node_modules', '__pycache__', 'bin', 'obj'}]
        if depth >= 7:
            dirs[:] = []
        for name in files:
            path = Path(directory) / name
            low = name.lower()
            if path.is_symlink():
                continue
            if low.endswith(('.csv', '.parquet')) and any(s in low for s in ('xau', 'eur', 'btc', 'market_daily')):
                stat = path.stat()
                item = {'path': str(path), 'bytes': stat.st_size, 'modified_utc': datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat()}
                if low.endswith('.csv') and stat.st_size:
                    with path.open('rb') as stream:
                        header = stream.readline(512).decode('utf-8', errors='replace').strip()
                        if header.startswith(('timestamp,', 'time,', 'datetime,')):
                            item['header'] = header
                            item['first_time'] = stream.readline(512).decode('utf-8', errors='replace').split(',')[0]
                            stream.seek(max(0, stat.st_size - 4096))
                            rows = stream.read().splitlines()
                            if rows:
                                item['last_time'] = rows[-1].decode('utf-8', errors='replace').split(',')[0]
                prices.append(item)
            if low in {'xau_macro_event_snapshot.json', 'cbot_bridge_health.json'}:
                try:
                    raw = json.loads(path.read_text())
                    # An explicit allow-list prevents accidental credential/account logging.
                    snapshots.append({'path': str(path), 'fields': {k: raw.get(k) for k in (
                        'ProducedUtc', 'CoverageFromUtc', 'CoverageToUtc', 'ForexFactoryOk', 'BlsOk')},
                        'has_errors': bool(raw.get('Errors')),
                        'yield_nominal_present': bool(raw.get('Dgs10')), 'yield_real_present': bool(raw.get('Dfii10'))})
                except (OSError, ValueError):
                    snapshots.append({'path': str(path), 'readable': False})

unit = subprocess.run(['systemctl', 'show', 'rizan-f3m-bridge.service',
                       '--property=ActiveState,StateDirectory,WorkingDirectory,User'], capture_output=True, text=True)
prices.sort(key=lambda item: item['modified_utc'], reverse=True)
print(json.dumps({'date_utc': datetime.now(timezone.utc).isoformat(), 'dotnet': shutil.which('dotnet'),
                  'service': unit.stdout.strip(), 'price_files_total': len(prices),
                  'price_files_newest': prices[:80], 'snapshot_status': snapshots[:12]}, separators=(',', ':')))

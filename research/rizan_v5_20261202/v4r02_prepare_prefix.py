#!/usr/bin/env python3
"""Restore the exact physical pre-July2020 M1 feature prefix from CP18 inputs."""
from pathlib import Path
import hashlib,json
root=Path(__file__).resolve().parent/'growth_train_2020'
d=root/'v4r02_prefix';d.mkdir(exist_ok=False);info={}
expected={
 'xau_2012_2026.csv':(882315,'bab4e8f9183dee59290f07de34ff3a4c12b973166867c96d5207e762d0f7865a'),
 'eur_2012_2026.csv':(930565,'79e1edce157bfdf104117836ed7c16a029277eff7fd8d3e487f79d3640f26497'),
 'BTCUSD_M1.csv':(787680,'c1af7fdf6ec49eacd2339de3fc4a7ae63fc002b88854c462e3ae1c70883186fe')}
for n,(want,h0) in expected.items():
 c=0;last=None
 with (root/n).open('rb') as f,(d/n).open('xb') as g:
  g.write(next(f))
  for line in f:
   if line[:10]>=b'2020-07-01':break
   g.write(line);c+=1;last=line.split(b',',1)[0]
 with (d/n).open('rb') as f:h=hashlib.file_digest(f,'sha256').hexdigest()
 assert (c,h)==(want,h0)
 info[n]={'rows':c,'last':last.decode(),'sha256':h}
(d/'input_audit.json').write_text(json.dumps(info,indent=2)+'\n');print(json.dumps(info,indent=2))

from pathlib import Path
import hashlib,json
r=Path(__file__).resolve().parent; expected=json.loads((r/'native_phase_a_inputs/manifest.json').read_text())
for name,m in expected.items():
 src=r/'native_inputs'/name;dst=r/'native_phase_a_inputs'/name;cut=m['cutoff_exclusive'].encode();n=0
 with src.open('rb') as f,dst.open('wb') as w:
  w.write(next(f))
  for l in f:
   if l[:10]>=cut:break
   w.write(l);n+=1
 with dst.open('rb') as f:sha=hashlib.file_digest(f,'sha256').hexdigest()
 assert sha==m['sha256'] and n==m['rows'],(name,n,sha,m)
 print(name,n,sha,flush=True)

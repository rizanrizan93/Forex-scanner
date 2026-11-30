"""Export the research-only observation streams, not preselected strategy decisions.
Input: audited phase10m_regime_inputs.npz (a,e,features) from the Phase10M checkpoint.
No future shadow results are supplied to the native selector before their exit time.
"""
import argparse,hashlib
from pathlib import Path
import numpy as np

def main():
    ap=argparse.ArgumentParser();ap.add_argument("input",type=Path);ap.add_argument("output",type=Path);args=ap.parse_args()
    z=np.load(args.input);a,e,ft=z["a"],z["e"],z["features"]
    assert len(a)==len(e)==len(ft)
    ends=e[:,:,0].max(1)
    ret=np.where(e[:,:,11]>0,e[:,:,9],e[:,:,1])/np.maximum(e[:,:,4],1e-9)
    assert (ends>a[:,0]*60).all()
    d=args.output;d.mkdir(parents=True,exist_ok=True)
    with (d/"signals.tsv").open("w") as f:
        for i,x in enumerate(a):
            k=[int(x[0]*60),int(x[1]),int(x[2]),int(x[6])]
            f.write("\t".join(map(str,k+ft[i].tolist()))+"\n")
    with (d/"settled.tsv").open("w") as f:
        for i in sorted(range(len(a)),key=lambda i:(ends[i],i)):
            f.write("\t".join(map(str,[int(ends[i]),i]+ret[i].tolist()))+"\n")
    for p in sorted(d.glob("*.tsv")):print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
if __name__=="__main__":main()

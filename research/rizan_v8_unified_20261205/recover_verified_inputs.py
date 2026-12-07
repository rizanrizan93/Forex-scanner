"""Recover canonical M1 files from a GitHub artifact ZIP or nested tar.zst; never substitute data."""
import hashlib
import pathlib
import shutil
import subprocess
import sys
import tempfile
import zipfile
from run_replay import CANONICAL

def recover(archive, dest):
    with tempfile.TemporaryDirectory() as temp:
        temp=pathlib.Path(temp)
        files={}
        with zipfile.ZipFile(archive) as z:
            for n in z.namelist():
                name=pathlib.PurePosixPath(n).name
                if name in CANONICAL:
                    if name in files: raise ValueError("Duplicate feed "+name)
                    with z.open(n) as a, (temp/name).open("wb") as b: shutil.copyfileobj(a,b)
                    files[name]=temp/name
            if set(files)!=set(CANONICAL):
                inner=[n for n in z.namelist() if pathlib.PurePosixPath(n).name in ("RIZAN_V8_CANONICAL_CACHE_CP31.zip","RIZAN_V4_VERIFIED_NATIVE_INPUTS_20261201.tar.zst")]
                if len(inner)!=1: raise ValueError("No recognized inner archive")
                n=inner[0]; p=temp/pathlib.PurePosixPath(n).name
                with z.open(n) as a,p.open("wb") as b: shutil.copyfileobj(a,b)
                if p.suffix==".zip": return recover(p,dest)
                members=subprocess.check_output(["tar","--zstd","-tf",str(p)],text=True).splitlines()
                for name in CANONICAL:
                    matches=[m for m in members if pathlib.PurePosixPath(m).name==name]
                    if len(matches)!=1: raise ValueError("Missing or duplicate "+name)
                    with (temp/name).open("wb") as b:
                        subprocess.run(["tar","--zstd","-xOf",str(p),matches[0]],stdout=b,check=True)
                    files[name]=temp/name
        for name,sha in CANONICAL.items():
            with files[name].open("rb") as f:
                if hashlib.file_digest(f,"sha256").hexdigest()!=sha: raise ValueError("Checksum mismatch "+name)
        for name in CANONICAL: shutil.move(str(files[name]),dest/name)
        print("Verified canonical inputs: 3/3")
        return True

if __name__=="__main__":
    try: recover(pathlib.Path(sys.argv[1]),pathlib.Path(sys.argv[2]))
    except (ValueError,KeyError,OSError,zipfile.BadZipFile,subprocess.CalledProcessError) as e:
        print("Candidate rejected:",e)
        sys.exit(2)

"""Recover both frozen 8962 seed tapes from the verified standalone source transfer."""
from pathlib import Path
import argparse, base64, gzip, hashlib, re, struct

def sha(b):
    return hashlib.sha256(b).hexdigest()

def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('standalone_transfer', type=Path)
    cli.add_argument('output_dir', type=Path)
    args = cli.parse_args()
    expected = {
        0: (3594, '44a46b8f7602a88ddad061d27f3e3fae6a6de5a0707e4cd841871b20500b6097'),
        1: (1952, 'd2509096badce916ad40d6d0a6d491e10a2e97e859934a219e2d46fa9f8c3343'),
    }
    mods = {1, 2, 3, 4, 6, 7, 8, 9}
    targets = {'native_seed/base8300_symbol0.bin.gz': 0, 'native_seed/base8300_symbol1.bin.gz': 1}
    gate = 'native_seed/gate_D1_756.txt'
    recovered = {}
    for path, digest, b64 in re.findall(r'^FILE (\S+) ([a-f0-9]{64})\n(.*?)^END$', args.standalone_transfer.read_text(), flags=re.M|re.S):
        if path not in targets and path != gate:
            continue
        b = base64.b64decode(''.join(b64.split()), validate=True)
        assert sha(b) == digest, path
        if path == gate:
            assert digest == '2a98eb2f6e5adb00a2e7e292838b66afbe9a9abeefcea7a4e18b13e35ae74156'
            recovered['gate_D1_756.txt'] = b
            continue
        sym = targets[path]
        raw = gzip.decompress(b)
        assert len(raw) % 40 == 0 and all(struct.unpack_from('<i', raw, k+12)[0] == sym for k in range(0,len(raw),40))
        keep = b''.join(raw[k:k+40] for k in range(0,len(raw),40) if struct.unpack_from('<i',raw,k+20)[0] >> 8 in mods)
        assert (len(keep)//40,sha(keep)) == expected[sym], path
        recovered[f'base8962_symbol{sym}.bin'] = keep
    assert len(recovered) == 3
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for name, b in sorted(recovered.items()):
        (args.output_dir/name).write_bytes(b)
        print(sha(b), name)

if __name__ == '__main__':
    main()

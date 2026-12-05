"""Reverse the CP20/CP22 test perturbation on its known market-price grids."""
import argparse
from pathlib import Path

from run_replay import CANONICAL, SHOCK_END, TEST_CUT, digest

PRICE_DECIMALS = {"xau_2012_2026.csv": 3, "eur_2012_2026.csv": 5, "BTCUSD_M1.csv": 2}


def restore(shock, output):
    output.mkdir(parents=True)
    for name, expected in CANONICAL.items():
        temporary = output / (name + ".partial")
        with (shock / name).open("rb") as source, temporary.open("wb") as target:
            for line in source:
                if TEST_CUT <= line[:10] < SHOCK_END:
                    fields = line.rstrip(b"\n").split(b",")
                    for i in range(1, 5):
                        fields[i] = str(round(float(fields[i]) / 1.10, PRICE_DECIMALS[name])).encode()
                    line = b",".join(fields) + b"\n"
                target.write(line)
        if digest(temporary) != expected:
            raise ValueError(f"Expected canonical SHA-256 did not match {name}")
        temporary.rename(output / name)
        print(name, expected, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("shock", type=Path)
    parser.add_argument("output", type=Path)
    options = parser.parse_args()
    restore(options.shock, options.output)

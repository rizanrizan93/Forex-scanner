"""Retrieve both official ALFRED real-time-period JSON exports for CP68."""
import argparse
import json
import os
from pathlib import Path
from urllib.error import URLError
from urllib.parse import urlencode
from urllib.request import urlopen

from prepare_v9_xau_point_in_time import load_vintages


ENDPOINT = "https://api.stlouisfed.org/fred/series/observations"
SERIES = ("DFII10","DGS10")


def fetch(key, series):
    args = {"api_key":key,"series_id":series,"observation_start":"2011-11-01",
            "observation_end":"2026-11-13","realtime_start":"1776-07-04",
            "realtime_end":"9999-12-31","file_type":"json","output_type":1,"limit":100000}
    try:
        with urlopen(f"{ENDPOINT}?{urlencode(args)}",timeout=30) as response:
            body = response.read()
    except (URLError,TimeoutError) as exc:
        # The request URL contains the API key. Do not emit the URL or exception text.
        status = getattr(exc,"code",None)
        raise RuntimeError(f"ALFRED request failed for {series}, HTTP={status or 'unavailable'}") from None
    load_vintages(json.loads(body))
    return body


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--output",type=Path,required=True)
    a = p.parse_args()
    key = os.environ.get("FRED_API_KEY")
    if not key:
        p.error("FRED_API_KEY is not configured in the execution environment")
    blobs = {series:fetch(key,series) for series in SERIES}
    a.output.mkdir(parents=True,exist_ok=False)
    for series,body in blobs.items():
        (a.output/f"{series}.json").write_bytes(body)


if __name__=="__main__":
    main()

"""Download original ALFRED real-time-period tables from its public data form."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
from datetime import date
from html.parser import HTMLParser
from io import StringIO
import json
from pathlib import Path
import subprocess
import time
from zipfile import ZipFile

from prepare_v9_xau_point_in_time import load_vintages
from run_replay import digest


SERIES = ("DFII10", "DGS10")
START = "2011-11-01"
CUTOFF = "2026-11-13"
FORMS = "https://alfred.stlouisfed.org/series/downloaddata?seid="
BATCH = 450


class FormVintages(HTMLParser):
    def __init__(self):
        super().__init__()
        self.inside = False
        self.vintages = []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "select":
            self.inside = attrs.get("id") == "form_selected_vintage_dates"
        elif tag == "option" and self.inside:
            self.vintages.append(date.fromisoformat(attrs["value"]).isoformat())

    def handle_endtag(self, tag):
        if tag == "select":
            self.inside = False


def download(url, destination, fields=()):
    if destination.exists():
        return
    pending = destination.with_suffix(destination.suffix + ".partial")
    args = ["curl", "--silent", "--show-error", "--location", "--fail", "--max-time", "60",
            "--retry", "2", "--retry-delay", "3", "--output", str(pending)]
    for key, value in fields:
        args.extend(("--data-urlencode", f"{key}={value}"))
    subprocess.run([*args, url], check=True)
    pending.replace(destination)


def read_archive(archive, series, dates):
    with ZipFile(archive) as package:
        readme = package.read("README.txt").decode()
        block = readme.split("Vintage Dates Specified:\n", 1)[1]
        reported = {line.strip() for line in block.splitlines() if line and not line.startswith("-")}
        if reported != set(dates) or f"Series ID: {series}\n" not in readme:
            raise ValueError(f"ALFRED did not confirm the requested vintage coverage in {archive.name}")
        if "Output Format: Observations by Real-Time Period" not in readme:
            raise ValueError(f"Unexpected ALFRED export format in {archive.name}")
        csv_body = package.read("obs._by_real-time_period.csv").decode("utf-8-sig")
    rows = []
    for row in csv.DictReader(StringIO(csv_body)):
        rows.append({"date":row["period_start_date"],"value":row[series] or ".",
                     "realtime_start":row["realtime_start_date"],
                     "realtime_end":row["realtime_end_date"] or "9999-12-31"})
    return rows


def fetch_series(series, out):
    url = FORMS + series
    local_form = out / f"{series}-form.html"
    download(url, local_form)
    parser = FormVintages()
    parser.feed(local_form.read_text())
    earlier = max(d for d in parser.vintages if d <= START)
    vintages = sorted({earlier, CUTOFF, *(v for v in parser.vintages if START < v <= CUTOFF)})
    # Each official archive reports its selected vintages and original effective periods.
    records, exports = {}, {}
    for start in range(0, len(vintages), BATCH):
        dates = vintages[start:start+BATCH]
        fields = [("form[units]","lin"),("form[obs_start_date]",START),("form[obs_end_date]",CUTOFF),
                  ("form[file_type]","1"),("form[file_format]","csv"),("form[download_data]","")]
        for vintage in dates:
            field = "form[selected_vintage_dates][]" if vintage in parser.vintages else "form[entered_vintage_dates]"
            fields.append((field,vintage))
        archive = out / f"{series}-{BATCH}-{start//BATCH:02}.zip"
        download(url, archive, fields)
        rows = read_archive(archive, series, dates)
        for row in rows:
            key = row["date"], row["realtime_start"]
            if key in records and records[key] != row:
                raise ValueError(f"Conflicting vintages for {series}, {key}")
            records[key] = row
        exports[archive.name] = dict(sha256=digest(archive), vintages=len(dates), rows=len(rows),
                                     first_vintage=dates[0], last_vintage=dates[-1])
        print(f"{series} verified {start+len(dates)}/{len(vintages)} vintage dates",flush=True)
        time.sleep(1)
    # Preserve the original historic effective-period data. The wrapper matches the preparer's API format.
    source = dict(series=series, source=url, count=len(records), offset=0, output_type=1,
                  realtime_start=vintages[0], realtime_end=CUTOFF, observations=[records[k] for k in sorted(records)])
    load_vintages(source)
    output = out / f"{series}.json"
    output.write_text(json.dumps(source,separators=(",",":"))+"\n")
    return dict(sha256=digest(output), rows=len(records), vintages=len(vintages),
                first_vintage=vintages[0], last_vintage=vintages[-1],
                form_sha256=digest(local_form), archives=exports)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.mkdir(parents=True,exist_ok=True)
    with ThreadPoolExecutor(max_workers=len(SERIES)) as pool:
        data = dict(zip(SERIES,pool.map(lambda series:fetch_series(series,args.output),SERIES)))
    manifest = dict(kind="ALFRED_OFFICIAL_PUBLIC_FORM_EXPORT", observation_start=START,
                    observation_end=CUTOFF, script_sha256=digest(Path(__file__)), series=data)
    (args.output/"manifest.json").write_text(json.dumps(manifest,indent=2)+"\n")


if __name__ == "__main__":
    main()

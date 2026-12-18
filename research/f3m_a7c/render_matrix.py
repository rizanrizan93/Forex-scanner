#!/usr/bin/env python3
"""Render the verified A8 status as a table of measured historical results."""
import argparse
import json
from pathlib import Path


def result_label(row):
    return "2012–2026 kontinu" if row["continuous"] else str(row["start"])


def metric(value, template):
    return "—" if value is None else template.format(value)


def render(status):
    rows, pending = status["rows"], status["missing"]
    completed, expected = status["completed_arms"], status["expected_arms"]
    if status["classification"] != "NATIVE_MEDIUM_REPLAY_STATUS":
        raise ValueError("Expected native A8 status")
    if len(rows) != completed or completed + len(pending) != expected:
        raise ValueError("A8 arm count mismatch")
    verdict = {None: "belum diuji", False: "belum terpenuhi", True: "terpenuhi"}
    adjacent = ", ".join(f"{cost}× {verdict[passed]}" for cost, passed in status["adjacent_2023_at_least_2024"].items())
    lines = [
        "# A8 RIZAN F3 Medium",
        "",
        f"{completed} dari {expected} arm historis selesai. Saldo awal $100 per arm. Tanggal cutoff menggunakan UTC.",
        "",
        f"Pemeriksaan saldo start 2023 ≥ start 2024 {adjacent}.",
        "",
        "| Start | Cutoff | Biaya | F3 Original | Medium frozen | Kandidat | Δ F3 | Δ Medium | Floating DD | Margin maks. | Basket | Basket/bulan | Switch | Bukti kurang | MC P95 |",
        "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        cells = [
            result_label(row), row["cutoff"][:10], f"{row['cost']}×",
            *(metric(row[key], "${:,.2f}") for key in ("f3", "medium_frozen", "candidate")),
            *(metric(row[key], "{:+.2f}%") for key in ("f3_improvement_pct", "improvement_pct")),
            *(metric(row[key], "{:.2f}%") for key in ("floating_dd", "max_margin")),
            str(row["baskets"]), metric(row["baskets_per_month"], "{:.2f}"),
            str(row["switches"]), f"{row['missing_evidence']}/{row['evaluations']}",
            metric(row["mc_sampled_equity_p95"], "{:.2f}%"),
        ]
        lines.append("| " + " | ".join(cells) + " |")
    lines.extend((
        "",
        "Bukti kurang menghitung evaluasi dengan bukti primer yang belum memenuhi syarat. "
        "MC P95 memakai block bootstrap dari kurva ekuitas yang tersampel. "
        "Monte Carlo yang menjalankan ulang selector dan eksekusi masih terbuka.",
        "",
    ))
    if pending:
        lines.extend(("Arm yang belum selesai " + ", ".join(f"{result_label(row)} {row['cost']}×" for row in pending) + ".", ""))
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("status", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.write_text(render(json.loads(args.status.read_text())))

"""Compare offline score-driven holds against verified A3 on matched ns-3 runs."""

import argparse
from collections import defaultdict
import csv
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from datasets.generate import write_table
from experiments.evaluate import describe
from experiments.recovery import collect


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--scores", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("provide a fresh output directory")
    binary = args.binary.resolve(strict=True)
    report = json.loads(args.scores.read_text(encoding="utf-8"))
    for name in ("manifest.json", "profiles.csv", "phy.csv"):
        digest = hashlib.sha256((args.data / name).read_bytes()).hexdigest()
        if digest != report["input_sha256"][name]:
            raise ValueError(f"score provenance mismatch for {name}")
    with (args.data / "profiles.csv").open(encoding="utf-8", newline="") as stream:
        test = [row for row in csv.DictReader(stream) if row["split"] == "test"]
    test_ids = {row["case_id"] for row in test}
    models = {name: report["models"][name] for name in ("radio_and_motion", "velocity_change_rule")}
    held = {}
    for name, model in models.items():
        if set(model["test_scores"]) != test_ids:
            raise ValueError(f"{name}: score coverage differs from held-out cases")
        held[name] = {
            case for case, score in model["test_scores"].items() if score > model["threshold"]
        }
    raw = defaultdict(list)
    with (args.data / "phy.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            case = row.pop("case_id")
            if case in test_ids:
                raw[case].append(row)

    rows = []
    with TemporaryDirectory(prefix="secureai-policy-replay-") as temporary:
        for entry in test:
            case = entry["case_id"]
            group = int(entry["rng_run"])
            speed = 10 + group % 3
            profile = entry["profile"]
            baseline = collect(binary, temporary, group, speed, "verified", profile, raw[case])
            held_run = None
            if any(case in cases for cases in held.values()):
                held_run = collect(
                    binary, temporary, group, speed, "withheld_for_review", profile, raw[case]
                )
            for policy in ("verified", *models):
                selected = held_run if case in held.get(policy, ()) else baseline
                rows.append({
                    "case_id": case,
                    "rng_run": group,
                    "profile": profile,
                    "policy": policy,
                    "held": int(selected is held_run),
                    "handover_completions": selected["handover_completions"],
                    "link_failures": selected["link_failures"],
                    "max_udp_rx_gap_ms": selected["max_udp_rx_gap_ms"],
                    "packet_loss_percent": selected["packet_loss_percent"],
                    "gap_change_vs_verified_ms": (
                        selected["max_udp_rx_gap_ms"] - baseline["max_udp_rx_gap_ms"]
                    ),
                })
            print(f"Replayed {case}", flush=True)

    summary = {}
    for policy in ("verified", *models):
        subset = [row for row in rows if row["policy"] == policy]
        summary[policy] = {
            "cases": len(subset),
            "held": sum(row["held"] for row in subset),
            "handover_completions": sum(row["handover_completions"] for row in subset),
            "runs_with_link_failure": sum(row["link_failures"] > 0 for row in subset),
            "longer_gap_cases": sum(row["gap_change_vs_verified_ms"] > 0 for row in subset),
            "shorter_gap_cases": sum(row["gap_change_vs_verified_ms"] < 0 for row in subset),
            "max_udp_rx_gap_ms": describe([row["max_udp_rx_gap_ms"] for row in subset]),
            "packet_loss_percent": describe([row["packet_loss_percent"] for row in subset]),
        }
    args.output.mkdir(parents=True, exist_ok=False)
    write_table(args.output / "runs.csv", rows)
    (args.output / "summary.json").write_text(
        json.dumps({
            "schema_version": 1,
            "score_sha256": hashlib.sha256(args.scores.read_bytes()).hexdigest(),
            "policies": summary,
        }, indent=2, allow_nan=False) + "\n", encoding="utf-8",
    )


if __name__ == "__main__":
    main()

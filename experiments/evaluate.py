"""Run matched handover experiments and report simulator and host measurements."""

import argparse
import hashlib
import json
from pathlib import Path
import random
import statistics
import subprocess
from tempfile import TemporaryDirectory

from datasets.generate import parse_trace, write_table


CASES = {
    "stock_a3": ("a3", "none", 1, None),
    "verified_overlay": ("secure", "none", 1, "allow"),
    "missing_credential": ("secure-unprovisioned", "none", 0, "reject"),
    "invalid_credential": ("secure-invalid-key", "none", 0, "reject"),
    "high_risk_fixture": ("secure", "high", 0, "review"),
}
SPEEDS = (10, 12)
METRICS = (
    "handover_latency_ms", "udp_loss_fraction", "udp_payload_goodput_mbps",
    "verification_mean_us", "host_cpu_s", "peak_rss_kib",
)


def only(output, event):
    rows = parse_trace(output, event)
    if len(rows) != 1:
        raise ValueError(f"expected exactly one {event}, found {len(rows)}")
    return rows[0]


def collect(binary, directory, rng_run, speed, case):
    mode, fixture, expected_completions, action = CASES[case]
    usage = directory / "usage.txt"
    process = subprocess.run(
        ["/usr/bin/time", "-f", "%U %S %M", "-o", str(usage), str(binary),
         f"--handover={mode}", f"--riskFixture={fixture}", "--seed=1",
         f"--run={rng_run}", f"--speedMps={speed}"],
        cwd=directory, capture_output=True, text=True, timeout=60,
    )
    if process.returncode:
        raise ValueError(
            f"{case}, RNG run {rng_run}, {speed} m/s exited with {process.returncode}\n"
            f"{process.stdout}{process.stderr}"
        )
    user, system, peak_rss = usage.read_text().split()
    output = process.stdout
    traffic = only(output, "baseline")
    summary = only(output, "handover_summary")
    reports = parse_trace(output, "target_measurement")
    completed = parse_trace(output, "handover_complete")
    decisions = parse_trace(output, "security_decision")
    if len(completed) != expected_completions or int(summary["completions"]) != len(completed):
        raise ValueError(f"{case}: unexpected completion count")
    if int(summary["target_reports"]) != len(reports) or not reports:
        raise ValueError(f"{case}: inconsistent measurement count")
    if action is None:
        if decisions:
            raise ValueError("stock A3 emitted overlay decisions")
    elif (
        len(decisions) != len(reports)
        or any(row["policy_action"] != action for row in decisions)
        or sorted((row["time_ns"], row["target_cell_id"]) for row in decisions)
        != sorted((row["time_ns"], row["target_cell_id"]) for row in reports)
    ):
        raise ValueError(f"{case}: inconsistent policy decisions")

    sent, received = int(traffic["tx_packets"]), int(traffic["rx_packets"])
    if not 0 <= received <= sent or sent == 0:
        raise ValueError(f"{case}: invalid packet counters")
    return {
        "case": case,
        "rng_run": rng_run,
        "speed_mps": speed,
        "target_reports": len(reports),
        "handover_starts": int(summary["starts"]),
        "handover_completions": len(completed),
        "final_cell_id": int(summary["final_cell_id"]),
        "handover_latency_ms": float(completed[0]["rrc_latency_ms"]) if completed else None,
        "tx_packets": sent,
        "rx_packets": received,
        "rx_after_handover": int(summary["rx_after_handover"]),
        "udp_loss_fraction": (sent - received) / sent,
        "udp_payload_goodput_mbps": received * 512 * 8 / (8 * 1e6),
        "allows": sum(row["policy_action"] == "allow" for row in decisions),
        "rejects": sum(row["policy_action"] == "reject" for row in decisions),
        "reviews": sum(row["policy_action"] == "review" for row in decisions),
        "verification_mean_us": statistics.mean(
            float(row["verification_host_us"]) for row in decisions
        ) if decisions else None,
        "host_cpu_s": float(user) + float(system),
        "peak_rss_kib": int(peak_rss),
    }


def describe(values):
    return {
        "n": len(values),
        "mean": statistics.mean(values) if values else None,
        "sample_sd": statistics.stdev(values) if len(values) > 1 else None,
    }


def paired(rows):
    stock = {(row["rng_run"], row["speed_mps"]): row for row in rows if row["case"] == "stock_a3"}
    treated = [row for row in rows if row["case"] == "verified_overlay"]
    groups = sorted({row["rng_run"] for row in treated})
    rng = random.Random(42)
    bootstrap = [rng.choices(range(len(groups)), k=len(groups)) for _ in range(5000)]
    results = {}
    for metric in ("handover_latency_ms", "udp_loss_fraction", "udp_payload_goodput_mbps",
                   "host_cpu_s", "peak_rss_kib"):
        by_group = {group: [] for group in groups}
        for row in treated:
            group = row["rng_run"]
            control = stock[group, row["speed_mps"]]
            by_group[group].append(row[metric] - control[metric])
        differences = [statistics.mean(by_group[group]) for group in groups]
        means = sorted(statistics.mean(differences[index] for index in sample) for sample in bootstrap)
        results[metric] = {
            **describe(differences),
            "bootstrap_95_percentile_interval": [means[125], means[4874]],
        }
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rng-runs", type=int, default=6)
    args = parser.parse_args()
    if args.rng_runs < 2 or args.output.exists():
        parser.error("provide at least two RNG runs and a fresh output directory")

    binary = args.binary.resolve(strict=True)
    with TemporaryDirectory(prefix="secureai-evaluation-") as temporary:
        directory = Path(temporary)
        rows = []
        for group in range(1, args.rng_runs + 1):
            for speed in SPEEDS:
                for case in CASES:
                    rows.append(collect(binary, directory, group, speed, case))
            print(f"Completed RNG group {group}/{args.rng_runs}", flush=True)

    arms = {}
    for case in CASES:
        observations = [row for row in rows if row["case"] == case]
        arms[case] = {
            "runs": len(observations),
            **{
                measure: sum(row[measure] for row in observations)
                for measure in ("handover_starts", "handover_completions", "allows", "rejects", "reviews")
            },
            "metrics": {
                metric: describe([row[metric] for row in observations if row[metric] is not None])
                for metric in METRICS
            },
        }
    with binary.open("rb") as stream:
        binary_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    summary = {
        "schema_version": 1,
        "simulator_sha256": binary_digest,
        "rng_seed": 1,
        "rng_groups": args.rng_runs,
        "speeds_mps": SPEEDS,
        "arms": arms,
        "paired_overlay_minus_stock": paired(rows),
    }
    args.output.mkdir(parents=True, exist_ok=False)
    write_table(args.output / "runs.csv", rows)
    (args.output / "summary.json").write_text(
        json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

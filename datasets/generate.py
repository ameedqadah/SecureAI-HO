"""Generate a grouped Phase 6 dataset from the SecureAI-HO simulator."""

import argparse
import csv
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory


SCENARIOS = {
    "secure": ("valid", "mutually_verified"),
    "secure-unprovisioned": ("invalid_credential", "unprovisioned"),
    "secure-invalid-key": ("invalid_credential", "verification_failed"),
}
SPLITS = {1: "train", 2: "train", 3: "validation", 4: "validation", 5: "test", 6: "test"}
SPEEDS = (10, 12)


def parse_trace(output, event):
    return [
        dict(field.split("=", 1) for field in line.split()[1:])
        for line in output.splitlines()
        if line.startswith(event + " ")
    ]


def event_key(event):
    return int(event["time_ns"]), int(event["target_cell_id"])


def collect(binary, directory, run_id, run, speed, mode):
    result = subprocess.run(
        [binary, f"--handover={mode}", "--seed=1", f"--run={run}", f"--speedMps={speed}"],
        cwd=directory,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    case_name = f"{run_id} (RNG run {run}, speed {speed}, {mode})"
    if result.returncode:
        raise ValueError(f"{case_name} exited with {result.returncode}\n{result.stdout}{result.stderr}")

    measurements = parse_trace(result.stdout, "target_measurement")
    decisions = parse_trace(result.stdout, "security_decision")
    summaries = parse_trace(result.stdout, "handover_summary")
    traffic = parse_trace(result.stdout, "baseline")
    if not measurements or len(summaries) != 1 or len(traffic) != 1:
        raise ValueError(f"{run_id}: missing measurements or run summaries")
    keys = [event_key(event) for event in measurements]
    by_key = {event_key(event): event for event in decisions}
    if len(keys) != len(set(keys)) or len(decisions) != len(by_key) or set(keys) != set(by_key):
        raise ValueError(f"{run_id}: measurement and decision keys do not join one-to-one")
    if keys != sorted(keys) or int(summaries[0]["target_reports"]) != len(keys):
        raise ValueError(f"{run_id}: invalid report order or count")

    features, outcomes = [], []
    label, expected_reason = SCENARIOS[mode]
    for index, measurement in enumerate(measurements, start=1):
        key = event_key(measurement)
        decision = by_key[key]
        reason = decision["reason"]
        if reason != expected_reason:
            raise ValueError(f"{run_id}: unexpected verification result {reason}")
        expected_action = "allow" if reason == "mutually_verified" else "reject"
        action = decision.get("policy_action", expected_action)
        if action != expected_action:
            raise ValueError(f"{run_id}: unexpected policy action {action}")
        event_id = f"{run_id}-report{index}"
        source_rsrp = int(measurement["source_rsrp_range"])
        target_rsrp = int(measurement["target_rsrp_range"])
        features.append({
            "event_id": event_id,
            "run_id": run_id,
            "first_report": int(index == 1),
            "time_ns": key[0],
            "source_cell_id": int(measurement["source_cell_id"]),
            "target_cell_id": key[1],
            "speed_mps": speed,
            "source_rsrp_range": source_rsrp,
            "target_rsrp_range": target_rsrp,
            "rsrp_range_delta": target_rsrp - source_rsrp,
            "target_rsrq_range": int(measurement["target_rsrq_range"])
            if "target_rsrq_range" in measurement else None,
        })
        outcomes.append({
            "event_id": event_id,
            "ground_truth": label,
            "verification_reason": reason,
            "allowed": int(action == "allow"),
        })

    summary = {
        "run_id": run_id,
        "rng_group": f"seed1-run{run}",
        "split": SPLITS[run],
        "scenario": mode,
        "seed": 1,
        "rng_run": run,
        "speed_mps": speed,
        **summaries[0],
        "tx_packets": int(traffic[0]["tx_packets"]),
        "rx_packets": int(traffic[0]["rx_packets"]),
    }
    del summary["mode"]
    return features, outcomes, summary


def write_table(path, rows):
    with path.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=tuple(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    output = args.output.resolve()
    if output.exists():
        parser.error(f"output already exists: {output}")

    features, outcomes, summaries = [], [], []
    with TemporaryDirectory(prefix="secureai-ho-") as directory:
        for run in SPLITS:
            for speed in SPEEDS:
                for mode in SCENARIOS:
                    run_id = f"r{len(summaries) + 1:03d}"
                    new_features, new_outcomes, summary = collect(
                        binary, directory, run_id, run, speed, mode
                    )
                    features.extend(new_features)
                    outcomes.extend(new_outcomes)
                    summaries.append(summary)

    output.mkdir(parents=True, exist_ok=False)
    write_table(output / "measurements.csv", features)
    write_table(output / "outcomes.csv", outcomes)
    write_table(output / "runs.csv", summaries)
    with binary.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    manifest = {
        "schema_version": 1,
        "simulator_sha256": digest,
        "runs": len(summaries),
        "measurement_rows": len(features),
        "split_by_rng_run": SPLITS,
        "speeds_mps": SPEEDS,
        "scenario_modes": list(SCENARIOS),
    }
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(summaries)} runs and {len(features)} joined measurement rows to {output}")


if __name__ == "__main__":
    main()

"""Collect fixed pre-decision PHY windows with independent mobility labels."""

import argparse
import hashlib
import json
import math
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from datasets.generate import parse_trace, write_table


CUTOFF_NS = 2_000_000_000
SAMPLES_NS = tuple(range(200_000_000, CUTOFF_NS, 200_000_000))
SPLITS = {
    "train": (range(1, 11), ("steady", "drift")),
    "validation": (range(11, 17), ("steady", "drift", "weave")),
    "test": (range(17, 25), ("steady", "drift", "weave", "stop-go")),
}


def collect(binary, directory, case_id, rng_run, speed, profile):
    command = [
        str(binary), "--handover=secure", "--recordPhy=1", f"--mobilityProfile={profile}",
        "--seed=1", f"--run={rng_run}", f"--speedMps={speed}",
    ]
    result = subprocess.run(command, cwd=directory, capture_output=True, text=True, timeout=60)
    if result.returncode:
        raise ValueError(
            f"{case_id}, {profile}, RNG run {rng_run} failed\n{result.stdout}{result.stderr}"
        )
    decisions = parse_trace(result.stdout, "security_decision")
    if len(decisions) != 1 or int(decisions[0]["time_ns"]) < CUTOFF_NS:
        raise ValueError(f"{case_id}, {profile}, RNG run {rng_run}: invalid pre-decision window")
    samples = parse_trace(result.stdout, "ue_phy")
    keys = {(int(row["time_ns"]), int(row["serving"])) for row in samples}
    expected = {(time, serving) for time in SAMPLES_NS for serving in (0, 1)}
    if keys != expected or len(samples) != len(expected):
        raise ValueError(f"{case_id}: missing or duplicate UE PHY samples")
    for row in samples:
        if not all(math.isfinite(float(row[key])) for key in (
            "rsrp_dbm", "rsrq_db", "vx_mps", "vy_mps",
        )):
            raise ValueError(f"{case_id}: non-finite PHY sample")
    return decisions[0]["time_ns"], [{"case_id": case_id, **row} for row in samples]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("provide a fresh output directory")
    binary = args.binary.resolve(strict=True)
    cases, measurements = [], []
    with TemporaryDirectory(prefix="secureai-mobility-") as temporary:
        for split, (rng_runs, profiles) in SPLITS.items():
            for rng_run in rng_runs:
                speed = 10 + rng_run % 3
                for profile in profiles:
                    case_id = f"m{len(cases) + 1:03d}"
                    first_decision, rows = collect(binary, temporary, case_id, rng_run, speed, profile)
                    cases.append({
                        "case_id": case_id,
                        "rng_run": rng_run,
                        "split": split,
                        "profile": profile,
                        "first_decision_ns": first_decision,
                    })
                    measurements.extend(rows)
            print(f"Collected {split} split", flush=True)

    args.output.mkdir(parents=True, exist_ok=False)
    write_table(args.output / "profiles.csv", cases)
    write_table(args.output / "phy.csv", measurements)
    with binary.open("rb") as stream:
        binary_digest = hashlib.file_digest(stream, "sha256").hexdigest()
    manifest = {
        "schema_version": 1,
        "simulator_sha256": binary_digest,
        "cutoff_ns": CUTOFF_NS,
        "seed": 1,
        "cases": len(cases),
        "phy_rows": len(measurements),
    }
    (args.output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {len(cases)} windows and {len(measurements)} PHY samples")


if __name__ == "__main__":
    main()

"""Observe radio link failure and reconnection after a withheld handover."""

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from datasets.generate import parse_trace, write_table
from experiments.evaluate import describe, only


CASES = {
    "verified": ("secure", "none", "allow"),
    "invalid_key": ("secure-invalid-key", "none", "reject"),
    "withheld_for_review": ("secure", "high", "review"),
}


def collect(binary, directory, rng_run, speed, case, profile="steady", expected_phy=None):
    mode, fixture, action = CASES[case]
    result = subprocess.run(
        [str(binary), f"--handover={mode}", f"--riskFixture={fixture}", "--observeRecovery=1",
         "--seed=1", f"--run={rng_run}", f"--speedMps={speed}", f"--mobilityProfile={profile}",
         f"--recordPhy={int(expected_phy is not None)}"],
        cwd=directory, capture_output=True, text=True, timeout=60,
    )
    if result.returncode:
        raise ValueError(f"{case}, run {rng_run}, {speed} m/s failed\n{result.stdout}{result.stderr}")
    output = result.stdout
    handover = only(output, "handover_summary")
    recovery = only(output, "recovery_summary")
    traffic = only(output, "baseline")
    connections = parse_trace(output, "rrc_connection")
    failures = parse_trace(output, "rrc_link_failure")
    decisions = parse_trace(output, "security_decision")
    if expected_phy is not None and parse_trace(output, "ue_phy") != expected_phy:
        raise ValueError(f"{case}, run {rng_run}, {profile}: changed pre-decision measurements")
    if (
        len(connections) != int(recovery["connections"])
        or len(failures) != int(recovery["link_failures"])
        or not decisions
        or any(row["policy_action"] != action for row in decisions)
    ):
        raise ValueError("inconsistent recovery or policy events")

    initial, *later = connections
    first_failure = failures[0] if failures else None
    failure_ns = int(first_failure["time_ns"]) if first_failure else None
    reconnected = next(
        (row for row in later if failure_ns is not None and int(row["time_ns"]) > failure_ns),
        None,
    )
    reconnected_ns = int(reconnected["time_ns"]) if reconnected else None
    before_rx = int(recovery["rx_before_first_failure_ns"])
    after_rx = int(recovery["rx_after_first_failure_ns"])
    failure_rx_gap = None
    if before_rx and after_rx:
        if failure_ns is None or not before_rx <= failure_ns <= after_rx:
            raise ValueError("invalid UDP gap around failure")
        failure_rx_gap = (after_rx - before_rx) / 1e6
    sent, received = int(traffic["tx_packets"]), int(traffic["rx_packets"])
    if sent != 1800 or not 0 <= received <= sent:
        raise ValueError("unexpected UDP packet counters")
    return {
        "case": case,
        "rng_run": rng_run,
        "speed_mps": speed,
        "gate_action": action,
        "gate_events": len(decisions),
        "initial_cell": int(initial["cell_id"]),
        "final_cell": int(handover["final_cell_id"]),
        "handover_completions": int(handover["completions"]),
        "link_failures": len(failures),
        "additional_connections": len(later),
        "first_failure_ns": failure_ns,
        "post_failure_connection_ns": reconnected_ns,
        "post_failure_cell": int(reconnected["cell_id"]) if reconnected else None,
        "failure_to_connection_ms": (reconnected_ns - failure_ns) / 1e6
        if reconnected_ns is not None else None,
        "udp_rx_gap_at_first_failure_ms": failure_rx_gap,
        "max_udp_rx_gap_ms": int(recovery["max_rx_gap_ns"]) / 1e6,
        "tx_packets": sent,
        "rx_packets": received,
        "packet_loss_percent": 100 * (sent - received) / sent,
    }


def summarize(rows):
    return {
        "runs": len(rows),
        "completed_handovers": sum(row["handover_completions"] for row in rows),
        "runs_with_link_failure": sum(row["link_failures"] > 0 for row in rows),
        "runs_with_post_failure_connection": sum(row["post_failure_cell"] is not None for row in rows),
        "runs_reconnecting_to_different_cell": sum(
            row["post_failure_cell"] is not None and row["post_failure_cell"] != row["initial_cell"]
            for row in rows
        ),
        "gate_events": sum(row["gate_events"] for row in rows),
        "metrics": {
            metric: describe([row[metric] for row in rows if row[metric] is not None])
            for metric in (
                "failure_to_connection_ms", "udp_rx_gap_at_first_failure_ms",
                "max_udp_rx_gap_ms", "packet_loss_percent",
            )
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("provide a fresh output directory")
    binary = args.binary.resolve(strict=True)
    rows = []
    with TemporaryDirectory(prefix="secureai-recovery-") as temporary:
        for rng_run in range(1, 7):
            for speed in (10, 12):
                for case in CASES:
                    rows.append(collect(binary, temporary, rng_run, speed, case))
            print(f"Completed recovery RNG group {rng_run}/6", flush=True)
    with binary.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    data = {
        "schema_version": 1,
        "observation_seconds": 19,
        "simulator_sha256": digest,
        "arms": {case: summarize([row for row in rows if row["case"] == case]) for case in CASES},
    }
    args.output.mkdir(parents=True, exist_ok=False)
    write_table(args.output / "runs.csv", rows)
    (args.output / "summary.json").write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()

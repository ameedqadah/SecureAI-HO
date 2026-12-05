"""Verify transaction traces on the two-cell Phase 13 UDP link."""

import argparse
import csv
import hashlib
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from datasets.generate import parse_trace


def by_id(output, event):
    rows = parse_trace(output, event)
    indexed = {int(row["transaction_id"]): row for row in rows}
    if len(indexed) != len(rows):
        raise ValueError(f"Repeated {event} for one transaction")
    return indexed


def check(output, delay, validity, mode, expected):
    nominations = by_id(output, "candidate_nomination")
    decisions = by_id(output, "security_decision")
    times = by_id(output, "network_auth")
    starts = by_id(output, "handover_start")
    ends = by_id(output, "handover_complete")
    if not nominations or nominations.keys() != decisions.keys() or times.keys() != decisions.keys():
        raise ValueError("Incomplete transaction trace")
    events = parse_trace(output, "auth_exchange")
    if any(int(e["transaction_id"]) not in nominations for e in events):
        raise ValueError("Unmatched security exchange")
    rows = []
    for tid, nomination in nominations.items():
        decision = decisions[tid]
        action = decision["policy_action"]
        elapsed = int(times[tid]["elapsed_us"])
        if (action != expected or (int(decision["time_ns"]) - int(nomination["time_ns"]))
                != elapsed * 1000):
            raise ValueError("Policy or simulated interval mismatch")
        stages = [e for e in events if int(e["transaction_id"]) == tid]
        stage_names = [e["event"] for e in stages]
        replies = [e for e in stages if e["event"] == "confirmation_rx"]
        udp_rtt_us = None
        # Two 70-byte link frames serialized at 10 Mbps.
        rtt = 2000 * delay + 112
        if mode == "secure-invalid-key":
            reason = "network_timeout"
            if "target_rejected" not in stage_names or replies:
                raise ValueError("Mismatched target credential trace")
        else:
            if len(replies) != 1 or "target_verified" not in stage_names:
                raise ValueError("Missing protected exchange")
            transmit = [e for e in stages if e["event"] == "request_tx"]
            if len(transmit) != 1:
                raise ValueError("Expected a single transmitted request")
            udp_rtt_us = (int(replies[0]["time_ns"]) - int(transmit[0]["time_ns"])) / 1000
            if udp_rtt_us != rtt:
                raise ValueError("UDP arrival differs from modeled propagation and serialization")
            reason = ("network_timeout" if rtt >= 100000 else
                      "candidate_stale" if rtt > validity * 1000 else "mutually_verified")
        timeout = reason == "network_timeout"
        if decision["reason"] != reason or times[tid]["result"] != reason:
            raise ValueError("Incorrect terminal reason")
        if elapsed != (100000 if timeout else rtt):
            raise ValueError("Incorrect decision timestamp")
        if timeout and replies and "obsolete_confirmation" not in stage_names:
            raise ValueError("Late UDP confirmation was not discarded")
        if (tid in starts) != (action == "allow") or (tid in ends) != (tid in starts):
            raise ValueError("RRC outcome differed from correlated policy decision")
        host_us = float(decision["verification_host_us"])
        if host_us <= 0:
            raise ValueError("Missing host cryptographic timing")
        rows.append(dict(transaction_id=tid, policy=action, reason=reason,
                         decision_elapsed_us=elapsed, udp_rtt_us=udp_rtt_us,
                         host_crypto_us=host_us,
                         rrc_latency_ms=ends[tid]["rrc_latency_ms"] if tid in ends else ""))
    if starts.keys() - nominations.keys() or ends.keys() != starts.keys():
        raise ValueError("Unmatched RRC trace")
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    args.output.mkdir(parents=True, exist_ok=False)
    with binary.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    rows = []
    for seed in (1, 2):
        for delay, validity, mode, risk, expected in (
            (10, 100, "secure", "none", "allow"),
            (49, 100, "secure", "none", "allow"),
            (50, 100, "secure", "none", "reject"),
            (10, 10, "secure", "none", "reject"),
            (10, 100, "secure-invalid-key", "none", "reject"),
            (10, 100, "secure", "high", "review"),
        ):
            case = f"s{seed}-{delay}-{validity}-{mode}-{risk}"
            command = [str(binary), f"--handover={mode}", "--networkAuth=1", f"--seed={seed}",
                       f"--networkDelayMs={delay}", f"--candidateValidityMs={validity}",
                       f"--riskFixture={risk}"]
            if expected == "reject" and mode == "secure":
                command.append("--expectNetworkReject=1")
            with TemporaryDirectory() as work:
                run = subprocess.run(command, capture_output=True, text=True, cwd=work, timeout=60)
            (args.output / f"{case}.log").write_text(run.stdout + run.stderr, encoding="utf-8")
            run.check_returncode()
            for row in check(run.stdout, delay, validity, mode, expected):
                rows.append(dict(case=case, seed=seed, binary_sha256=digest, **row))
    with (args.output / "transactions.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    print(f"Verified 12 simulation runs and {len(rows)} transactions")


if __name__ == "__main__":
    main()

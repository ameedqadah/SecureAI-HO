"""Collect actual source A3 reports and asynchronous transaction traces for three gNBs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory

from datasets.generate import parse_trace
from experiments.phase13 import by_id


def collect(binary, seed, mode, extra):
    args = [f"--seed={seed}", "--run=1", "--threeGnb=1", "--networkAuth=1",
            f"--handover={mode}", *extra]
    with TemporaryDirectory() as work:
        run = subprocess.run([binary, *args], cwd=work, capture_output=True, text=True, timeout=60)
    if run.returncode:
        raise ValueError(f"{args}\n{run.stdout}{run.stderr}")
    events = {key: parse_trace(run.stdout, key) for key in (
        "gnb_position", "a3_neighbour", "candidate_nomination", "auth_exchange",
        "network_auth", "security_decision", "handover_start", "handover_complete",
        "baseline", "reference_summary", "handover_summary", "rrc_connection", "rrc_link_failure")}
    reports = {}
    for row in events["a3_neighbour"]:
        reports.setdefault((row["report"], row["time_ns"], row["rnti"]), []).append(row)
    dual = sum({r["cell"] for r in rows} == {"2", "3"} for rows in reports.values())
    if not dual or dual != int(events["reference_summary"][0]["dual_reports"]):
        raise ValueError("No corroborated dual-neighbour report")
    nominations = by_id(run.stdout, "candidate_nomination")
    decisions = by_id(run.stdout, "security_decision")
    starts = by_id(run.stdout, "handover_start")
    ends = by_id(run.stdout, "handover_complete")
    if nominations.keys() != decisions.keys() or starts.keys() != ends.keys():
        raise ValueError("Incomplete transaction evidence")
    allowed = {i for i, row in decisions.items() if row["policy_action"] == "allow"}
    if allowed != starts.keys() or len(allowed) != int(mode == "secure" and not extra):
        raise ValueError("Unexpected handover admission")
    failures = events["rrc_link_failure"]
    final_cell = events["handover_summary"][0]["final_cell_id"]
    if not allowed and final_cell != events["rrc_connection"][0]["cell_id"]:
        if not failures or not any(row["cell_id"] == final_cell and
                                   int(row["time_ns"]) > int(failures[0]["time_ns"])
                                   for row in events["rrc_connection"][1:]):
            raise ValueError("Cell change without a recorded post-failure connection")
    for i, nom in nominations.items():
        matches = [rows for (_, t, rnti), rows in reports.items()
                   if t == nom["time_ns"] and rnti == nom["rnti"]]
        if len(matches) != 1 or max(matches[0], key=lambda r: int(r["rsrp_range"]))["cell"] != nom["target_cell_id"]:
            raise ValueError("Nomination differs from stock A3 report choice")
        if i in allowed and (ends[i]["cell_id"] != nom["target_cell_id"] or
                             decisions[i]["reason"] != "mutually_verified"):
            raise ValueError("Incorrect admitted target")
        stages = [row["event"] for row in events["auth_exchange"] if int(row["transaction_id"]) == i]
        if nom["target_cell_id"] == "2":
            if mode == "secure-invalid-key" and ("target_rejected" not in stages or "confirmation_tx" in stages):
                raise ValueError("Credential veto missing at target")
            if extra and ("obsolete_confirmation" not in stages or decisions[i]["reason"] != "network_timeout"):
                raise ValueError("Late confirmation not observed and discarded")
        elif decisions[i]["reason"] != "unprovisioned":
            raise ValueError("Unprovisioned target was not rejected")
    return {"args": args, "events": events}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    if args.output.exists():
        parser.error("Choose a fresh output file")
    with binary.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    cases = {}
    for case, mode, extra in (("verified", "secure", []), ("invalid key", "secure-invalid-key", []),
                              ("timeout", "secure", ["--networkDelayMs=60", "--expectNetworkReject=1"])):
        cases[case] = collect(binary, 1, mode, extra)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump({"binary_sha256": digest, "cases": cases}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main()

"""Evaluate held-out mobility outliers on measured ns-3 PHY windows."""

import argparse
from collections import defaultdict
import csv
from hashlib import file_digest
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score


BENIGN = {"steady", "drift"}
HELD_OUT = "stop-go"
FEATURES = (
    "median_rsrp_margin_db", "margin_trend_db_s", "margin_step_sd_db",
    "median_candidate_rsrq_db", "longitudinal_speed_sd_mps", "lateral_speed_rms_mps",
    "max_velocity_change_mps",
)


def extract(rows, cutoff, first_decision):
    groups = defaultdict(dict)
    for row in rows:
        time = int(row["time_ns"])
        serving = int(row["serving"])
        if serving not in (0, 1) or time >= min(cutoff, first_decision) or serving in groups[time]:
            raise ValueError("ambiguous or post-decision PHY observation")
        groups[time][serving] = row
    timeline = sorted(groups)
    if len(timeline) < 3 or any(set(groups[time]) != {0, 1} for time in timeline):
        raise ValueError("incomplete time series")
    source, candidate = zip(*((groups[time][1], groups[time][0]) for time in timeline))
    margin = np.array([
        float(neighbor["rsrp_dbm"]) - float(serving["rsrp_dbm"])
        for serving, neighbor in zip(source, candidate)
    ])
    velocity = np.array([[float(row["vx_mps"]), float(row["vy_mps"])] for row in source])
    rsrq = [float(row["rsrq_db"]) for row in candidate]
    duration_seconds = (timeline[-1] - timeline[0]) / 1e9
    values = [
        np.median(margin), (margin[-1] - margin[0]) / duration_seconds,
        np.std(np.diff(margin)), np.median(rsrq), np.std(velocity[:, 0]),
        np.sqrt(np.mean(velocity[:, 1] ** 2)),
        np.max(np.linalg.norm(np.diff(velocity, axis=0), axis=1)),
    ]
    if not np.isfinite(values).all():
        raise ValueError("non-finite feature")
    return values


def load(data):
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema_version"] != 1:
        raise ValueError("unsupported mobility schema")
    with (data / "profiles.csv").open(encoding="utf-8", newline="") as stream:
        profiles = list(csv.DictReader(stream))
    phy = defaultdict(list)
    with (data / "phy.csv").open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream):
            phy[row["case_id"]].append(row)
    if (
        len(profiles) != len(phy) or {row["case_id"] for row in profiles} != set(phy)
        or len(profiles) != manifest["cases"]
        or sum(map(len, phy.values())) != manifest["phy_rows"]
    ):
        raise ValueError("unmatched case IDs or unexpected manifest counts")
    partitions = {name: [] for name in ("train", "validation", "test")}
    memberships = {}
    for profile in profiles:
        split = profile["split"]
        group = profile["rng_run"]
        family = profile["profile"]
        if memberships.setdefault(group, split) != split:
            raise ValueError("an RNG group crosses dataset splits")
        if (split == "train" and family not in BENIGN) or (split != "test" and family == HELD_OUT):
            raise ValueError("invalid profile in training or calibration")
        case_id = profile["case_id"]
        values = extract(phy[case_id], manifest["cutoff_ns"], int(profile["first_decision_ns"]))
        partitions[split].append((case_id, family, values))
    return partitions


def summarize(values, validation_benign, test, scores):
    threshold = np.quantile(validation_benign, 0.95, method="higher")
    flagged = scores > threshold
    families = np.asarray([entry[1] for entry in test])
    by_family = {}
    for family in sorted(set(families)):
        mask = families == family
        by_family[family] = {"flagged": int(np.sum(flagged & mask)), "total": int(np.sum(mask))}
    matched = np.isin(families, [*sorted(BENIGN), HELD_OUT])
    truth = families[matched] == HELD_OUT
    return {
        "features": values,
        "threshold": float(threshold),
        "by_family": by_family,
        "held_out_roc_auc": roc_auc_score(truth, scores[matched]),
        "held_out_average_precision": average_precision_score(truth, scores[matched]),
        "test_scores": {entry[0]: float(score) for entry, score in zip(test, scores)},
    }


def evaluate(partitions):
    train, validation, test = (partitions[name] for name in ("train", "validation", "test"))
    training = np.asarray([entry[2] for entry in train])
    validation_benign = np.asarray([entry[2] for entry in validation if entry[1] in BENIGN])
    testing = np.asarray([entry[2] for entry in test])
    results = {}
    for name, width in (("radio_only", 4), ("radio_and_motion", len(FEATURES))):
        isolation = IsolationForest(n_estimators=128, random_state=42, n_jobs=1)
        isolation.fit(training[:, :width])
        results[name] = summarize(
            FEATURES[:width], -isolation.score_samples(validation_benign[:, :width]),
            test, -isolation.score_samples(testing[:, :width]),
        )
    results["velocity_change_rule"] = summarize(
        FEATURES[-1:], validation_benign[:, -1], test, testing[:, -1],
    )
    return {
        "schema_version": 1,
        "data_kind": "ns3_configured_mobility",
        "deployable": False,
        "held_out_profile": HELD_OUT,
        "split_counts": {name: len(items) for name, items in partitions.items()},
        "test_profiles": {case: family for case, family, _ in test},
        "models": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("provide a fresh output filename")
    report = evaluate(load(args.data))
    report["input_sha256"] = {}
    for name in ("manifest.json", "profiles.csv", "phy.csv"):
        with (args.data / name).open("rb") as stream:
            report["input_sha256"][name] = file_digest(stream, "sha256").hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name, result in report["models"].items():
        print(f"{name}: held-out ROC-AUC {result['held_out_roc_auc']:.3f}, {result['by_family']}")


if __name__ == "__main__":
    main()

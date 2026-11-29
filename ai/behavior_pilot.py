"""Evaluate benign-only anomaly scoring on labeled synthetic mobility windows."""

import argparse
import json
from pathlib import Path

import numpy as np
from sklearn.ensemble import IsolationForest
from sklearn.metrics import average_precision_score, roc_auc_score


SEED = 742
FEATURES = (
    "reports_per_window",
    "target_switch_fraction",
    "median_signal_margin_db",
    "margin_iqr_db",
)
BENIGN = ("routine", "benign_burst")
KNOWN = "unstable_target"
HELD_OUT = "weak_target_sequence"


def window(rng, family):
    """Return aggregate features from reports strictly before the window closes."""
    # Counts intentionally overlap between high-activity families. The label is
    # the generating policy, which is retained only for evaluation.
    count = int(np.clip(rng.poisson(6 if family == "routine" else 14), 3, 30))
    if family == KNOWN:
        switch_probability = rng.beta(8, 3)
    else:
        switch_probability = rng.beta(2, 8)
    switches = rng.random(count - 1) < switch_probability
    margin_center = rng.normal(-2.5 if family == HELD_OUT else 3.5, 2.0)
    margins = rng.normal(margin_center, rng.uniform(0.8, 3.5), size=count)
    q25, median, q75 = np.quantile(margins, [0.25, 0.5, 0.75])
    return count, float(switches.mean()), float(median), float(q75 - q25)


def episode(rng, group, families):
    return [(group, family, window(rng, family)) for family in families for _ in range(8)]


def evaluate(scores, threshold, rows):
    families = np.asarray([family for _, family, _ in rows])
    normal = np.isin(families, BENIGN)
    flagged = scores > threshold
    by_family = {}
    for family in (*BENIGN, KNOWN, HELD_OUT):
        mask = families == family
        by_family[family] = {
            "flagged": int(np.sum(flagged & mask)),
            "total": int(np.sum(mask)),
        }
    unknown_comparison = normal | (families == HELD_OUT)
    unknown_labels = ~normal[unknown_comparison]
    rate_matched = np.isin(families, ("benign_burst", HELD_OUT))
    return {
        "threshold": float(threshold),
        "by_family": by_family,
        "unknown_vs_benign_roc_auc": roc_auc_score(unknown_labels, scores[unknown_comparison]),
        "unknown_vs_benign_average_precision": average_precision_score(
            unknown_labels, scores[unknown_comparison]
        ),
        "unknown_vs_benign_burst_roc_auc": roc_auc_score(
            families[rate_matched] == HELD_OUT, scores[rate_matched]
        ),
    }


def run():
    # Spawn separate random streams so each episode group is an independent unit.
    streams = np.random.SeedSequence(SEED).spawn(32)
    groups = {
        "train": range(0, 16),
        "validation": range(16, 24),
        "test": range(24, 32),
    }
    families = {
        "train": BENIGN,
        "validation": (*BENIGN, KNOWN),
        "test": (*BENIGN, KNOWN, HELD_OUT),
    }
    splits = {
        split: [
            row
            for group in members
            for row in episode(np.random.default_rng(streams[group]), group, families[split])
        ]
        for split, members in groups.items()
    }
    train, validation, test = (splits[split] for split in ("train", "validation", "test"))
    model = IsolationForest(n_estimators=128, random_state=SEED, n_jobs=1)
    model.fit([values for _, _, values in train])
    validation_normal = np.asarray([values for _, family, values in validation if family in BENIGN])
    test_features = np.asarray([values for _, _, values in test])

    def threshold(scores):
        return np.quantile(scores, 0.95, method="higher")

    return {
        "data_kind": "synthetic_windows",
        "deployable": False,
        "seed": SEED,
        "features": FEATURES,
        "held_out_family": HELD_OUT,
        "split_groups": {split: list(members) for split, members in groups.items()},
        "split_counts": {split: len(rows) for split, rows in splits.items()},
        "isolation_forest": evaluate(
            -model.score_samples(test_features),
            threshold(-model.score_samples(validation_normal)),
            test,
        ),
        "report_rate_baseline": evaluate(
            test_features[:, 0], threshold(validation_normal[:, 0]), test
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    report = run()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    print(json.dumps({name: report[name] for name in ("isolation_forest", "report_rate_baseline")},
                     indent=2))


if __name__ == "__main__":
    main()

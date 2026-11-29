"""Evaluate the Phase 6 radio-only negative control."""

import argparse
import csv
from hashlib import file_digest
from importlib.metadata import version
import json
from pathlib import Path
import platform

import numpy as np
import shap
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from xgboost import XGBClassifier


FEATURES = (
    "speed_mps",
    "source_rsrp_range",
    "target_rsrp_range",
    "target_rsrq_range",
)
SPLITS = ("train", "validation", "test")
SEED = 42


def indexed_csv(path, key):
    with path.open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    indexed = {row[key]: row for row in rows}
    if len(rows) != len(indexed):
        raise ValueError(f"duplicate {key} in {path.name}")
    return indexed


def load_split(data):
    manifest = json.loads((data / "manifest.json").read_text(encoding="utf-8"))
    if manifest["schema_version"] != 1:
        raise ValueError("expected telemetry schema version 1")
    runs = indexed_csv(data / "runs.csv", "run_id")
    measurements = indexed_csv(data / "measurements.csv", "event_id")
    outcomes = indexed_csv(data / "outcomes.csv", "event_id")
    if measurements.keys() != outcomes.keys():
        raise ValueError("measurement and outcome keys differ")
    if len(runs) != manifest["runs"] or len(measurements) != manifest["measurement_rows"]:
        raise ValueError("CSV dimensions differ from the manifest")

    groups = {}
    for run in runs.values():
        group = run["rng_group"]
        split = run["split"]
        if split not in SPLITS or groups.setdefault(group, split) != split:
            raise ValueError(f"invalid or crossed split for {group}")

    rows = {split: [] for split in SPLITS}
    first_reports = set()
    for event_id, measurement in measurements.items():
        run_id = measurement["run_id"]
        run = runs[run_id]
        if measurement["first_report"] != "1":
            continue
        if run_id in first_reports:
            raise ValueError(f"multiple first reports for {run_id}")
        first_reports.add(run_id)
        label = outcomes[event_id]["ground_truth"]
        if label not in {"valid", "invalid_credential"}:
            raise ValueError(f"unexpected credential label: {label}")
        values = [float(measurement[name]) if measurement[name] else np.nan for name in FEATURES]
        rows[run["split"]].append((event_id, values, int(label == "invalid_credential")))

    if first_reports != set(runs):
        raise ValueError("every run must have one first report")
    result = {}
    for split, samples in rows.items():
        if {sample[2] for sample in samples} != {0, 1}:
            raise ValueError(f"{split} needs both credential classes")
        event_ids, values, labels = zip(*samples)
        result[split] = (event_ids, np.asarray(values), np.asarray(labels))
    return result


def evaluate(y, probability):
    prediction = probability >= 0.5
    tn, fp, fn, tp = confusion_matrix(y, prediction, labels=[0, 1]).ravel().tolist()
    return {
        "accuracy": accuracy_score(y, prediction),
        "precision": precision_score(y, prediction, zero_division=0),
        "recall": recall_score(y, prediction, zero_division=0),
        "f1": f1_score(y, prediction, zero_division=0),
        "roc_auc": roc_auc_score(y, probability),
        "average_precision": average_precision_score(y, probability),
        "brier": brier_score_loss(y, probability),
        "false_positive_rate": fp / (fp + tn),
        "false_negative_rate": fn / (fn + tp),
        "confusion_matrix": [[tn, fp], [fn, tp]],
    }


def select_model(factory, depths, train_x, train_y, validation_x, validation_y):
    candidates = []
    for depth in depths:
        model = factory(max_depth=depth, n_estimators=64, random_state=SEED, n_jobs=1)
        model.fit(train_x, train_y)
        score = brier_score_loss(validation_y, model.predict_proba(validation_x)[:, 1])
        candidates.append((depth, score, model))
    depth, _, model = min(candidates, key=lambda candidate: candidate[1])
    return model, depth, [{"max_depth": d, "validation_brier": s} for d, s, _ in candidates]


def run(data):
    splits = load_split(data)
    _, train_x, train_y = splits["train"]
    _, validation_x, validation_y = splits["validation"]
    test_ids, test_x, test_y = splits["test"]
    imputer = SimpleImputer(strategy="median", keep_empty_features=True)
    train_x = imputer.fit_transform(train_x)
    validation_x = imputer.transform(validation_x)
    test_x = imputer.transform(test_x)

    dummy = DummyClassifier(strategy="prior").fit(train_x, train_y)
    predictions = {"prior": dummy.predict_proba(test_x)[:, 1]}
    tuning = {}
    for name, factory in (("random_forest", RandomForestClassifier), ("xgboost", XGBClassifier)):
        model, depth, candidates = select_model(
            factory, (1, 2, 4), train_x, train_y, validation_x, validation_y
        )
        predictions[name] = model.predict_proba(test_x)[:, 1]
        tuning[name] = {"selected_max_depth": depth, "candidates": candidates}
        if name == "random_forest":
            forest = model

    explanation = shap.TreeExplainer(forest)(test_x)
    contributions = explanation.values[:, :, 1]
    base_values = explanation.base_values[:, 1]
    reconstructed = base_values + contributions.sum(axis=1)
    np.testing.assert_allclose(reconstructed, predictions["random_forest"], atol=1e-7)

    isolation = IsolationForest(n_estimators=64, random_state=SEED, n_jobs=1)
    isolation.fit(train_x[train_y == 0])
    normal_validation_scores = -isolation.score_samples(validation_x[validation_y == 0])
    threshold = np.quantile(normal_validation_scores, 0.95, method="higher")
    anomaly_scores = -isolation.score_samples(test_x)
    return {
        "purpose": "radio_only_negative_control",
        "deployable": False,
        "features": FEATURES,
        "random_state": SEED,
        "python": platform.python_version(),
        "packages": {name: version(name) for name in ("numpy", "scikit-learn", "xgboost", "shap")},
        "split_sizes": {split: len(values[0]) for split, values in splits.items()},
        "credential_metrics": {name: evaluate(test_y, values) for name, values in predictions.items()},
        "tuning": tuning,
        "isolation_forest": {
            "threshold": float(threshold),
            "validation_normal_samples": len(normal_validation_scores),
            "test_normal_flagged": int(np.sum((anomaly_scores > threshold) & (test_y == 0))),
            "test_normal_total": int(np.sum(test_y == 0)),
            "unknown_anomaly_status": "not_evaluated_no_independent_behavior_labels",
        },
        "random_forest_mean_absolute_shap": dict(
            zip(FEATURES, np.abs(contributions).mean(axis=0).tolist())
        ),
        "test_events": [
            {
                "event_id": event_id,
                "invalid_credential": int(test_y[index]),
                "probabilities": {name: float(values[index]) for name, values in predictions.items()},
                "anomaly_score": float(anomaly_scores[index]),
                "random_forest_shap_base": float(base_values[index]),
                "random_forest_shap": dict(zip(FEATURES, contributions[index].tolist())),
            }
            for index, event_id in enumerate(test_ids)
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error(f"output already exists: {args.output}")
    report = run(args.data)
    report["input_sha256"] = {}
    for name in ("manifest.json", "measurements.csv", "outcomes.csv", "runs.csv"):
        with (args.data / name).open("rb") as stream:
            report["input_sha256"][name] = file_digest(stream, "sha256").hexdigest()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        stream.write(json.dumps(report, indent=2, allow_nan=False) + "\n")
    for name, metrics in report["credential_metrics"].items():
        print(f"{name}: AUC={metrics['roc_auc']:.3f}, FPR={metrics['false_positive_rate']:.3f}")
    print(f"Wrote negative-control results to {args.output}")


if __name__ == "__main__":
    main()

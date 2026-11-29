# Phase 7 radio-only negative control

The [evaluation script](../ai/evaluate.py) asks whether radio measurements distinguish credential conditions when the same simulated setting is used across conditions. It uses only the first report from each run and allows four inputs: speed, source and target RSRP ranges, and target RSRQ range. Later reports depend on whether the gate allowed handover. The script uses event and run identifiers only to join and partition the data.

Median imputation is fitted on training data. Random Forest and XGBoost each try three maximum depths, selected by the validation Brier score. The test split is evaluated once at a fixed probability threshold of 0.5 and compared with a training-class-prior baseline. TreeSHAP explains the Random Forest test probabilities. The evaluator verifies that the attributions and base value reconstruct each prediction.

Isolation Forest trains on credential-valid samples. Its threshold is the empirical upper 95th percentile of the valid validation scores, with a strict greater-than decision. The sample is too small to estimate a false-alarm guarantee. The Phase 6 labels describe credential validity and provide no independent ground truth for unknown behavior. The evaluation artifact explicitly marks the models as unsuitable for deployment.

## Reproduce on Windows PowerShell

From the project root, use Windows Python 3.11 and the generated [Phase 6 dataset](dataset.md). The simulator remains in WSL.

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r ai/requirements-win-py311.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe ai/evaluate.py --data datasets/generated/phase6-verified --output results/runs/phase7-negative-control.json
```

Provide a fresh output filename for each execution. The JSON report records data hashes, configuration, metrics, tuning candidates and held-out explanations.

## Observed results

The evaluation used Python 3.11.9 and 12 first reports per split. Each split contains four valid and eight invalid-credential reports, with paired radio measurements across credential conditions.

| Model | ROC AUC | Precision | Recall | F1 | False-positive rate |
|---|---:|---:|---:|---:|---:|
| Class prior | 0.500 | 0.667 | 1.000 | 0.800 | 1.000 |
| Random Forest | 0.500 | 0.667 | 1.000 | 0.800 | 1.000 |
| XGBoost | 0.500 | 0.667 | 1.000 | 0.800 | 1.000 |

At the specified threshold, all three models predicted the invalid-credential class for all 12 test samples, so the observed confusion matrix was `[[0, 4], [0, 8]]` in valid/invalid class order. Both models selected depth 1. TreeSHAP reconstruction passed on all 12 events. Isolation Forest flagged zero of four valid test events using four valid validation events to set the threshold. Two evaluation runs generated identical JSON hashes.

The negative control establishes a limit for the current dataset and feature set. An unknown-behavior evaluation requires independently labeled, authenticated behavior with observable pre-decision differences and held-out scenario families.

[scikit-learn 1.7.2](https://pypi.org/project/scikit-learn/1.7.2/) · [XGBoost 3.0.5](https://pypi.org/project/xgboost/3.0.5/) · [SHAP 0.49.1](https://pypi.org/project/shap/0.49.1/)

# Phase 6 simulation telemetry

The [dataset generator](../datasets/generate.py) runs the Phase 4 simulator for six RNG runs, two speeds (10 and 12 m/s), and three credential conditions (valid, missing and mismatched). Each execution runs in a temporary Linux directory. The generator requires a successful simulator exit and a one-to-one match between target measurement reports and security decisions. It matches on exact simulation time in nanoseconds and target cell within each run.

| Output | Contents |
|---|---|
| `measurements.csv` | Event and run keys, report order, simulated time, source and target cell IDs, UE speed, RSRP ranges and their difference, and optional target RSRQ range |
| `outcomes.csv` | Fixture ground truth, observed verification reason and gate disposition by event key |
| `runs.csv` | RNG group, split, scenario, movement configuration, final serving cell, handover counts and UDP totals |
| `manifest.json` | Schema version, simulator executable SHA-256 and experiment matrix |

RSRP and RSRQ columns are encoded measurement ranges from the simulator. Missing RSRQ is a blank field. The report payload exists before a decision, even when the RRC trace callback is emitted after the gate callback at the same timestamp.

RNG runs 1–2 form the training split, 3–4 validation, and 5–6 test. Both speeds and all credential conditions from a single RNG run stay together. Use `event_id`, `run_id` and cell IDs for linking or auditing. Exclude them, scenario names, timestamps tied to the scenario schedule, decision reasons, and subsequent outcomes from behavioral features.

Use `first_report=1` when comparing pre-decision inputs. Follow-up reports are affected by the policy because rejection leaves the UE on the source, allowing more measurements. Missing and mismatched credentials are assigned fixture labels. Radio observations alone cannot establish credential validity. The pilot therefore supports testing ingestion and identifying confounding. Behavioral ML evaluation needs richer traces, varied conditions and independently labeled behavior.

## Generate in Ubuntu Bash

From the repository root, rebuild the simulator using the [security build instructions](security.md), then run:

```bash
python3 datasets/generate.py \
  --binary "$HOME/secureai-ho-toolchain/security-build/secureai-ho-secure" \
  --output datasets/generated/phase6
```

Use a fresh output directory. The verified matrix produced 36 runs and 164 joined measurement rows. Each split has 12 runs. The first report's timestamp and encoded radio measurements matched in all 12 RNG-run and speed groups across their three credential conditions. Generated data is excluded from Git.

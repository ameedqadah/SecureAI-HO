# SecureAI-HO | Final university submission

Development ended at **Phase 14**. SecureAI-HO is a one-UE 5G NR simulation in which a credential check and a decision policy can withhold the target nominated by stock A3 before RRC starts handover. Phase 14 records two eligible neighbours in the same source report. Cell 2 has a credential relationship in the verified case. ML scoring, policy replay with saved scores and post-quantum benchmarks are separate research experiments.

Start with the [final project summary, evidence tables and suggested figures](documentation/final-project-summary.md). The [campaign report](reports/research-report.md), [browser presentation](reports/defense.html) and [defense Q&A](reports/defense-qa.md) accompany it. Phase 15 and later proposals belong to [future work](documentation/future-work/phase15-plan.md).

## Demonstrate the recorded experiment

Extract the complete ZIP before opening any file. Open `reports/defense.html` in a browser for a nine-slide offline presentation. To run the interactive dashboard, use 64-bit Windows Python 3.11 and PowerShell in the extracted project root. The ZIP includes the Windows wheels, datasets, JSON reports, stylesheet and Streamlit configuration.

```powershell
py -3.11 -m venv dashboard/.venv
.\dashboard\.venv\Scripts\python.exe -m pip install --no-index --find-links dependencies/win-py311 -r dashboard/requirements-win-py311.txt
.\dashboard\.venv\Scripts\python.exe -m pip check
.\dashboard\.venv\Scripts\python.exe -m streamlit run dashboard/streamlit_app.py --server.address=127.0.0.1
```

Open `http://127.0.0.1:8501`. Stop the server with Ctrl+C.

1. In **Simulation runs**, choose **phase6-verified**. Compare **r001** (cell 2, 799/800 packets, zero denials) with **r003** (cell 1, 800/800 packets, five denials). Move **Reports shown** to inspect the visible decision log. The top metrics cover the full run.
2. In **Three-gNB reference**, select **verified** and report **1**. Cells 2 and 3 have RSRP indices 83 and 73. Transaction 1 allows cell 2 and completes RRC. Switch to **invalid key** or **timeout** to see seven decisions without a handover completion and the later recovery connection.
3. In **Research results**, inspect the credential classifier, synthetic behavior and PQC tables. Each panel downloads its original report. The dashboard reads saved artifacts. Mobility validation, recovery and the 60-run comparison have separate evidence files in the [summary](documentation/final-project-summary.md).

A Git-only checkout has the committed three-cell reference and campaign evidence. Use the dataset, ML and PQC guides below to generate the other artifacts, or use the submission ZIP. For internet-based Python installation from a checkout, omit `--no-index --find-links dependencies/win-py311`.

## Build and test the simulator

Use Ubuntu 24.04 x86-64 (native or WSL 2) and run as a regular user. Start in the extracted project root in Bash. Ubuntu package installation requires a configured package source. The ZIP includes Git source archives of ns-3.49 (`418210e8914e9f6bcb5cddbcc94a2cecb7853b68`) and 5G-LENA (`1205eefe82a7d66400ac6aafddef2f94a42dcd15`). The host OS, Python interpreters and compiler toolchain are installation prerequisites.

```bash
sudo apt-get update
sudo apt-get install -y python3 git g++-13 cmake ninja-build libc6-dev libssl-dev time
project="$PWD"
work=$(mktemp -d "$HOME/secureai-ho-final.XXXXXX")
tar -xzf dependencies/ns-3.49.tar.gz -C "$work"
tar -xzf dependencies/5g-lena.tar.gz -C "$work/ns-3.49/contrib"
cd "$work/ns-3.49"
CXX=g++-13 ./ns3 configure --enable-modules=nr --enable-examples --enable-tests
./ns3 build -j 4
python3 test.py --no-build --suite=nr-x2-handover
python3 test.py --no-build --suite=nr-x2-handover-measures
cd "$project"
cmake -S security -B "$work/build" -G Ninja -DCMAKE_CXX_COMPILER=g++-13 \
  -DNS3_BUILD="$work/ns-3.49/build"
cmake --build "$work/build" -j 4
ctest --test-dir "$work/build" --output-on-failure
binary="$work/build/secureai-ho-secure"
"$binary" --threeGnb=1 --networkAuth=1 --handover=secure
```

The integrated build registers **28** project CTest cases. With `NS3_BUILD` omitted, only three standalone security/policy suites are registered. Existing pinned installations can use their own absolute `ns-3.49/build` path for `NS3_BUILD`. For a Git-only checkout see the [pinned upstream fetch instructions](documentation/environment.md).

## Reproduce experiments without overwriting evidence

Continue from the same Bash session and project root. Each collector below requires a fresh output path. Use a new work directory for another repeat. The synchronous runner uses GNU time at `/usr/bin/time`. Compare simulated outcomes and decisions independently of binary hashes, process measurements and host crypto timing.

```bash
python3 -m experiments.phase14 --binary "$binary" --output "$work/three-gnb.json"
python3 -m experiments.phase13 --binary "$binary" --output "$work/async"
python3 -m experiments.evaluate --binary "$binary" --output "$work/campaign"
python3 datasets/generate.py --binary "$binary" --output "$work/phase6"
python3 -m datasets.collect_mobility --binary "$binary" --output "$work/mobility"
python3 -m experiments.recovery --binary "$binary" --output "$work/recovery"
python3 -m experiments.replay_policy --binary "$binary" \
  --data datasets/generated/mobility-pilot --scores results/runs/mobility-pilot.json \
  --output "$work/policy-replay"
```

The replay validates the saved score report against the original input files. The ZIP retains those inputs with their original manifest hashes. For a new mobility collection, evaluate it first and supply its matching scores.

For the offline Python experiments, run these commands in PowerShell from the extracted project root. Each run gets a fresh output directory. ML and PQC use separate environments.

```powershell
$out = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ("secureai-" + [guid]::NewGuid()))
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --no-index --find-links dependencies/win-py311 -r ai/requirements-win-py311.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe ai/evaluate.py --data datasets/generated/phase6-verified --output "$out/negative.json"
.\.venv\Scripts\python.exe ai/behavior_pilot.py --output "$out/behavior.json"
.\.venv\Scripts\python.exe ai/evaluate_mobility.py --data datasets/generated/mobility-pilot --output "$out/mobility.json"
py -3.11 -m venv pqc/.venv
.\pqc\.venv\Scripts\python.exe -m pip install --no-index --find-links dependencies/win-py311 -r pqc/requirements-win-py311.txt
.\pqc\.venv\Scripts\python.exe -m pip check
.\pqc\.venv\Scripts\python.exe pqc/benchmark.py --output "$out/pqc.json"
```

The [published campaign chart](reports/evidence/comparison.png) is included. To redraw it in the same PowerShell session, use the optional Windows Python 3.14 wheels:

```powershell
py -3.14 -m venv "$out/plot-env"
& "$out/plot-env/Scripts/python.exe" -m pip install --no-index --find-links dependencies/win-py314-plot matplotlib==3.10.8
& "$out/plot-env/Scripts/python.exe" -m experiments.plot reports/evidence/summary.json "$out/comparison.png"
```

## Find the source, evidence and methods

| Directory | Contents |
|---|---|
| `simulation/`, `security/`, `decision_engine/`, `tests/` | NR scenarios, A3 adapter, credential endpoints, asynchronous exchange, policy, CMake and regressions |
| `datasets/`, `experiments/` | Collectors, matched studies, offline replay and plotting |
| `ai/`, `pqc/`, `dashboard/` | Offline ML, primitive benchmarks and recorded-run dashboard, each with dependency pins |
| `reports/evidence/` | Original campaign table/statistics/figure, Phase 13 transactions and Phase 14 event record. The ZIP also carries the matched original Phase 13 raw logs. |
| `datasets/generated/`, `results/runs/` | ZIP evidence includes telemetry, model/benchmark reports, recovery, policy replay and archived research repeats |
| `dependencies/`, `SHA256SUMS` | ZIP-only third-party sources and wheels, plus a per-file integrity manifest at the ZIP root. After extraction use `sha256sum -c SHA256SUMS` in Linux Bash. |

Detailed methods are available for [radio/A3](documentation/handover.md), [security](documentation/security.md), [defensive fixtures](documentation/defense-fixtures.md), [policy](documentation/decision-engine.md), [telemetry](documentation/dataset.md), [ML](documentation/ml-evaluation.md), [mobility](documentation/mobility-validation.md), [PQC](documentation/pqc.md), [recovery](documentation/recovery.md), [standalone transport](documentation/security-transport.md), [integrated UDP](documentation/phase13.md) and the [three-gNB reference](documentation/phase14.md). Earlier phase guides describe their respective checkpoints. The final summary records the submission scope.

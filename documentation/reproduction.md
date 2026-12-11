# Reproduce SecureAI-HO

The [final README](../README.md) covers the self-contained submission ZIP, bundled dependencies and demonstration. A Git checkout contains the [campaign snapshot](../reports/evidence). The ZIP also includes the generated datasets and offline reports. Use fresh output paths for repeat runs.

## Simulator and regression suite

1. Use [Phase 1](environment.md) to build the pinned ns-3.49 and 5G-LENA revisions on Ubuntu 24.04. Keep that build under the Linux filesystem.
2. From the repository root in Ubuntu Bash, configure the project against that simulator build. Use a fresh CMake output directory for a clean checkout.

```bash
CXX=g++-13 cmake -S security -B "$HOME/secureai-ho-toolchain/reproduction-build" \
  -G Ninja -DNS3_BUILD="$HOME/secureai-ho-toolchain/ns-3.49/build"
cmake --build "$HOME/secureai-ho-toolchain/reproduction-build" -j 4
ctest --test-dir "$HOME/secureai-ho-toolchain/reproduction-build" --output-on-failure
```

The Phase 13 checkpoint registers 24 cases with `NS3_BUILD` set. Phase 14 adds four cases, giving 28 in the current build. Use the [Phase 13 guide](phase13.md) for the original matched UDP experiment and the [Phase 14 guide](phase14.md) for the three-cell evidence.

## End-to-end results

From the repository root in Ubuntu Bash:

```bash
python3 datasets/generate.py \
  --binary "$HOME/secureai-ho-toolchain/reproduction-build/secureai-ho-secure" \
  --output "$HOME/secureai-ho-toolchain/reproduction-build/phase6-repeat"
python3 -m experiments.evaluate \
  --binary "$HOME/secureai-ho-toolchain/reproduction-build/secureai-ho-secure" \
  --output "$HOME/secureai-ho-toolchain/reproduction-build/campaign-repeat"
```

Use fresh output directories. The dataset has 36 runs and 164 matched observations. The final campaign has 60 runs. Compare simulated fields against the [committed evidence](../reports/evidence/runs.csv). Host CPU, elapsed verification time, peak RSS and binary hashes can vary by build or host.

Continue in Windows PowerShell using the independent pinned environments for the [offline ML evaluation](ml-evaluation.md), [PQC benchmark](pqc.md) and [dashboard](dashboard.md). Plotting instructions are in the [evaluation guide](evaluation.md).

## Clean-source verification

A `git archive` snapshot of `0c84d3a` was extracted and built in a fresh CMake directory against the pinned upstream simulator build. All eight CTest suites passed. The three dataset CSVs matched byte for byte, and all 60 campaign rows matched on the simulated and policy fields. The offline ML evaluations, a short PQC correctness benchmark, and the dashboard AppTest also ran from the snapshot using the existing pinned Python environments.

## Defense format

Open [defense.html](../reports/defense.html) in a browser and use the navigation buttons or arrow keys. The deck reads its evidence figure from the adjacent `evidence` directory. Keep the directory layout when copying it to another machine. Browser printing outputs all nine slides. The main report includes the architecture and experiment diagrams, and the accompanying Q&A covers measurement and security limitations. The [final summary](final-project-summary.md) lists the recommended figures for the written report and PowerPoint.

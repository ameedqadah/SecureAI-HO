# SecureAI-HO — Phase 0 feasibility and implementation plan

## Status and environment

Planning draft. The Windows workspace was empty and Git reported no repository before this file was created. Windows reports NT build 26300. Git 2.55.0.windows.3 and Python 3.14.4 ran. The Python launcher also lists 3.11 and 3.15 installations. CMake, Ninja, g++, clang++, ns3 and Docker did not resolve on the current PATH. WSL is present, but distribution enumeration returned E_ACCESSDENIED. Linux availability and host capacity remain unverified.

Recommend Ubuntu 24.04 LTS under WSL 2, or native Ubuntu 24.04 LTS if WSL access is unavailable. Use Python 3.12, g++ 13.3, CMake 3.28.3 and Ninja 1.11.1 as the initial toolchain target. Record exact distro package revisions after setup. CTTC documents ns-3.49 with 5G-LENA 5g-lena-v5.2.y. Resolve the NR release branch to a full commit SHA before building and archive both source revisions. The upstream pairing is documented. The combined toolchain and host still need a local build and smoke test. Lock Python analysis and dashboard dependencies in their implementation phases after installation and import tests on Python 3.12. Use OpenSSL EVP as the candidate C++ crypto API and record its tested version in Phase 4.

Sources: [CTTC compatibility table](https://cttc-lena.gitlab.io/nr/html/), [ns-3.49 tag](https://gitlab.com/nsnam/ns-3-dev/-/tags/ns-3.49), [ns-3 Linux installation](https://www2.nsnam.org/docs/installation/html/linux.html), [Microsoft WSL](https://learn.microsoft.com/windows/wsl/reference), [Ubuntu Python](https://documentation.ubuntu.com/ubuntu-for-developers/howto/python-setup/), [g++](https://packages.ubuntu.com/noble/g%2B%2B-13), [CMake](https://packages.ubuntu.com/noble/cmake), [Ninja](https://packages.ubuntu.com/noble/ninja-build).

## Research question and scope

Does a policy that combines mandatory handover authentication checks with behavioral ML reduce adverse outcomes from abnormal but authenticated activity, compared with a rules-only secure policy, at an acceptable cost to benign handovers? The proposed contribution is a reproducible closed-loop comparison with paired radio scenarios, a pre-decision feature contract and held-out anomaly evaluation. A literature comparison must establish how this differs from existing systems before asserting novelty.

The 3GPP reference is Release 18. TS 38.300 describes NG-RAN mobility, TS 38.331 defines RRC procedures, and TS 33.501 §6.9 describes handover security context and key chaining, including NH and NCC. Peltonen, Sasse and Basin formally analyze security assumptions for four handover procedures. Use that paper and the commercial-network formal analysis to map assumptions and reported gaps to the procedures and releases each study examined.

[TS 38.300](https://portal.etsi.org/webapp/workprogram/Report_WorkItem.asp?WKI_ID=75731), [TS 38.331](https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/18.06.00_60/ts_138331v180600p.pdf), [TS 33.501](https://www.etsi.org/deliver/etsi_ts/133500_133599/133501/18.05.00_60/ts_133501v180500p.pdf), [Peltonen et al.](https://doi.org/10.1145/3448300.3467823), [commercial-network formal study](https://doi.org/10.1109/ISCTech60480.2023.00086).

Core scope is intra-frequency NR mobility within one simulated operator, with two gNBs for the first baseline and a third for alternative selection if validated. Start with TDD, repeatable mobility and continuous UDP traffic. CTTC documents X2 and measurement-driven A3 handovers under ideal and real RRC modes. X2 is the simulator interface used for the baseline. Standardized Xn/N2 signaling and a full production 5G Core are outside this model. Use only isolated synthetic event fixtures to validate defensive handling of stale or duplicate requests, unknown identities, mismatched context, abnormal request volume and held-out behavioral deviations. These experiments characterize the modeled layer.

[CTTC handover tests](https://cttc-lena.gitlab.io/nr/html/group__test.html).

## Proposed component interfaces

1. ns-3 C++ emits radio measurements and proposes a target. A gate evaluates the candidate before committing the handover. Confirm a suitable integration point in Phase 3 by tracing a denied candidate and verifying that UE serving-cell state remains unchanged.
2. The experimental overlay authenticates UE and target using locally provisioned identities and keys. Its context binds UE, source, target, protocol version and epoch. It uses HKDF-SHA256 for scoped keys, AES-GCM for authenticated context protection, and HMAC-SHA256 only for a distinct confirmation step if the reviewed flow requires it. Require per-key AEAD IV uniqueness and use authenticated sequence, challenge freshness and bounded timestamp checks. Commit replay state only after validation. Record failure reasons without logging keys.
3. The decision engine rejects on failed mandatory verification. A validated candidate can be admitted, flagged for review under an explicit disposition, or passed over for another independently verified candidate. A rules-only score is the comparison for an ML-assisted score. Radio viability, target load where observable, and trust history inform ranking.
4. The simulation writes versioned event rows and a run manifest. Join proposal, verification, decision and outcome records by run and attempt ID. Keep fixture labels in separate evaluation records. Python derives rolling features and trains offline. Phase 8 validates a bounded, reproducible inference interface and prediction parity before integrating scores into simulation. Streamlit reads saved artifacts and can replay simulation time.

[RFC 5869](https://datatracker.ietf.org/doc/rfc5869/), [NIST AES-GCM](https://csrc.nist.gov/pubs/sp/800/38/d/final), [NIST Zero Trust](https://csrc.nist.gov/pubs/sp/800/207/final).

## Evaluation design

- Compare the stock radio baseline, experimental secure overlay with rules, and the same overlay with rules and ML. Use matched configuration and assigned random streams across arms. Include benign mobility and traffic bursts alongside modeled security cases. Use the same scenario manifest and external candidate or fixture schedule where applicable. Separate prevention, detection and radio recovery outcomes.
- Train Random Forest first, compare XGBoost, and train Isolation Forest on benign data for held-out behavior tests. Fit preprocessing and tune thresholds within grouped training splits. Split by simulation run and hold out whole scenario families for the unknown anomaly test. Exclude raw identities, scenario labels, future outcomes and post-decision fields from features. Report a telemetry-only ablation to quantify the effect of explicit verification signals. Use SHAP on held-out examples.
- Report per-class precision, recall, F1, ROC-AUC and PR-AUC where defined, confusion matrices, false-positive and false-negative rates, and detection and prevention rates with explicit denominators. Record benign handover success, decision time, RRC handover latency, application interruption, loss, goodput, authentication time, added serialized bytes, process CPU time and peak RSS. Report policy denials and censoring separately so latency among successful handovers cannot hide failures.
- Use simulation time for network metrics and wall-clock or process CPU time for computational overhead. Attribute processing delays to simulated time only under an explicit calibrated model. Compare paired per-run differences, mean, standard deviation and 95% confidence intervals. Choose sample counts and acceptable latency and false-rejection limits after the pilot and before final evaluation.

## Phase gates and planned files

| Phase | Purpose and planned workspace files | Acceptance evidence |
|---|---|---|
| 0 | `documentation/phase-0.md` records scope, sources, architecture and evaluation | Review scope and confirm execution environment |
| 1 | `README.md`, `.gitignore`, `documentation/environment.md`, and a version manifest | Resolve Linux access, pin sources, compile and run upstream NR example and handover suites |
| 2 | `simulation/` and `mobility/` hold topology, mobility and traffic scenario | UE attaches and receives UDP traffic with traceable counters |
| 3 | `handover/` contains decision entry point and trace adapter | Measurement-triggered cell change and traffic after handover, with a verified pre-commit veto |
| 4 | `security/` and `tests/` contain the overlay and verification tests | Positive identity and context checks, negative freshness, sequence and integrity checks |
| 5 | `experiments/fixtures/` contains isolated defensive scenarios | Deterministic ground truth and testable event dispositions per fixture |
| 6 | `datasets/` and `experiments/` contain schema, generation and validation | Event joins, label coverage and disjoint split checks pass |
| 7 | `ai/` contains feature pipelines, training, evaluation and explanations | Grouped holdout metrics and reproducible model artifacts |
| 8 | `decision_engine/` contains policy and scoring adapter | Verified crypto veto under every model outcome and closed-loop replay with score parity |
| 9 | Optional `pqc/` and policy experiments | Third-cell ranking first if feasible. Separate calibrated classical, PQC and hybrid benchmark if funded by time |
| 10 | `dashboard/` reads simulation and evaluation results | Recorded runs render UE and gNB status, handovers, incidents, scores, charts and exports |
| 11 | `results/` holds versioned summaries and figures | Rerunnable paired experiments and statistical analysis |
| 12 | `reports/` and `documentation/` hold report, presentation, diagrams and defense notes | Fresh-checkout reproduction and verified results and citations |

Create directories when their phase needs them. Keep run configurations, schemas and compact summaries in Git. Exclude builds, environments and bulk outputs. Commit completed milestones with test evidence and record provenance for any external artifacts.

## Risks and extension criteria

Confirm real RRC behavior, available radio traces, and the pre-commit gate before integrating security. If the gate is unavailable, review the architecture before any simulator patch and describe replay-only evaluation explicitly if used. Guard against optimistic simulated latency, shifts in feature availability caused by policy choices, and excessive rejection under benign high load. Scope out physical jamming, real networks, credential compromise and production security guarantees for this experiment.

Optional work includes predictive handover, CHO, fast re-authentication, O-RAN RIC/xApp, slicing, federated learning, adversarial ML robustness and a digital twin. Check simulator support before selecting any extension. A separate PQC benchmark may measure ML-KEM key generation and encapsulation/decapsulation, ML-DSA signing/verification, and classical and hybrid establishment costs with established libraries and a reviewed combination scheme. Keep ML-KEM key establishment and ML-DSA authentication outcomes distinct.

[NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final), [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final).

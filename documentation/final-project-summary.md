# SecureAI-HO | Final project summary

**University submission, Phase 14 closure, 12 December 2026.** SecureAI-HO tests whether a source gNB can require credential verification before a measurement-driven handover starts, and what happens to delivery when the gate withholds a transfer. In the two-cell campaign, stock A3 and the synchronous verified overlay each completed 12/12 handovers. The gate rejected all 152 credential-invalid nominations. In the three-cell reference, both neighbours appeared in all 15 source reports. Only the verified case completed an A3 handover. The denied UE could still reconnect outside the gate. [Campaign records](../reports/evidence/runs.csv) · [Three-cell event trace](../reports/evidence/phase14-reference.json)

## System architecture and implementation

| Layer | Implementation and interface |
|---|---|
| Radio and mobility | C++23, ns-3.49 and CTTC 5G-LENA. A remote host sends UDP through the modeled EPC to one mobile UE. The baseline has two gNBs 250 m apart, one 20 MHz bandwidth part at 3.5 GHz, numerology 1, fixed TDD and UMi LOS without shadowing. The Phase 14 reference uses three gNBs and a different geometry. |
| Candidate nomination | The UE reports measurements. Stock A3 applies 1.5 dB hysteresis and 128 ms time-to-trigger and nominates the strongest eligible neighbour. A project-owned service access point (SAP) adapter intercepts the nomination before the gNB RRC handover call. |
| Credentials | A trusted in-process provisioner establishes a fresh shared root for a modeled UE–target relationship. OpenSSL HKDF-SHA256 derives direction-specific keys bound to protocol and identities. AES-256-GCM authenticates and encrypts each request and confirmation. Separate directional sequences generate 96-bit IVs. Receivers validate tag, expected context, sequence and simulation timestamp before advancing replay state. The confirmation authenticates the originating request sequence. |
| Decision and dispatch | Verification failure always rejects. With verification passed, an absent score or a finite score in [0, 0.8) allows. A negative, nonfinite or ≥0.8 score holds for review. Only an allow dispatches to RRC. The low/high fixtures use fixed scores 0.1/0.9. Review withholds the nomination until another evaluation. |
| Asynchronous variant | Phase 13 adds two UDP proxies on a dedicated 10 Mbps point-to-point link. A run-local transaction binds the RNTI and target nomination to the exchange. Duplicate nominations reuse the pending transaction. Supersession, withdrawal or source disconnect invalidates it. Before dispatch the gate checks current context, candidate age, request binding and the exclusive 100 ms exchange deadline. A packet tag supports tracing. Each transaction is consumed once. |
| Evidence and display | Python collectors join synchronous decisions by timestamp/target within run and asynchronous events by case/transaction ID. CSV/JSON preserve measured fields, configuration and provenance. Streamlit, pandas and Altair replay saved data. Separate Python programs implement scikit-learn/XGBoost/SHAP evaluation, cryptography-library PQC benchmarks and Matplotlib plotting. CMake, Ninja, GCC 13 and CTest build and verify the project. |

The baseline used 512-byte UDP payloads every 10 ms. The three-second connectivity check received 200/200. In the nine-second A3 check at seed/run 1 and 10 m/s, stock A3 completed once, delivered 799/800 packets and delivered 436 after completion. Tightening the native target floor withheld all five nominations and delivered 800/800 on the source. Local verifier fixtures checked duplicate, mismatched, expired and modified messages. All eight authenticated messages in the anomalous-burst fixture passed the credential layer, illustrating what possession of a valid key can establish. [Baseline](baseline.md) · [Handover](handover.md) · [Security design](security.md) · [Fixture observations](defense-fixtures.md) · [Policy](decision-engine.md)

## Matched synchronous experiment

Each of five arms used seed 1, six RNG runs, two speeds (10 and 12 m/s), nine simulated seconds and eight seconds of UDP traffic. For inference the two speed differences were averaged within each RNG run, then the six group means were resampled 5,000 times. Repeated nominations within a run are related observations. RRC latency is elapsed simulation time from UE handover start to successful completion. A withheld run has no RRC latency sample. [Protocol](evaluation.md) · [Per-arm statistics and paired intervals](../reports/evidence/summary.json)

| Arm | Runs completing A3 | Gate events | Mean RRC latency (ms) | Mean UDP loss |
|---|---:|---|---:|---:|
| Stock A3 | 12/12 | Native selection | 3.53455 | 0.125% |
| Verified overlay | 12/12 | 12 allowed | 3.53455 | 0.125% |
| Missing credential | 0/12 | 76 rejected | — | 0% |
| Invalid credential | 0/12 | 76 rejected | — | 0% |
| Verified, high-risk fixture | 0/12 | 76 held | — | 0% |

The original synchronous exchange averaged **29.98 ± 1.85 µs of host elapsed time** across run means. It advanced the simulation clock by zero. Paired differences in latency, loss and goodput were zero at logged precision. Overlay minus stock process CPU time averaged −0.015 s (descriptive 95% interval −0.038 to 0.006 s). Peak RSS differed by +2,820 KiB (2,763 to 2,881 KiB). These are whole-process, host-dependent observations. [Original campaign CSV](../reports/evidence/runs.csv)

## Transport timing and the Phase 14 reference

The standalone transport experiment measured a 40-byte UDP payload and 70 link bytes per direction. At 10 ms one way, the request arrived at 10.056 ms and the confirmation at 20.112 ms. At 50 ms one way, the confirmation arrived at 100.112 ms, after the 100 ms deadline. At 110 ms one way, the target classified the request as expired and sent no reply. [Transport experiment](security-transport.md)

The integrated Phase 13 study used two seeds, six conditions and one UE. All 48 transactions had one terminal decision. The four admissions had exactly one RRC start and completion each. The other conditions generated more nominations because the UE remained on the source. [Transaction CSV](../reports/evidence/phase13-transactions.csv) · [Integrated experiment](phase13.md)

| Integrated condition | Transactions | UDP RTT | Terminal time / disposition | RRC completions |
|---|---:|---:|---|---:|
| 10 ms one way, valid | 2 | 20.112 ms | 20.112 ms, allow | 2 |
| 49 ms one way, valid | 2 | 98.112 ms | 98.112 ms, allow | 2 |
| 50 ms one way, valid | 11 | 100.112 ms | 100 ms, timeout | 0 |
| 10 ms one way, candidate age limit 10 ms | 11 | 20.112 ms | 20.112 ms, stale | 0 |
| 10 ms one way, invalid key | 11 | No reply | 100 ms, timeout | 0 |
| 10 ms one way, verified high fixture | 11 | 20.112 ms | 20.112 ms, review | 0 |

Phase 14 holds seed/run 1, speed 10 m/s, a nine-second horizon and the geometry fixed. The UE starts at (100, 0, 1.5) m and moves east. Cells 1–3 are at (−320, 0, 10), (150, 12, 10) and (128, −12, 10) m. At 0.328001 s the UE was at x = 103.28 m. Its source report contained RSRP indices 61 (serving), 83 (cell 2) and 73 (cell 3). A3 nominated cell 2. Only that target had a credential relationship configured in the verified case. [Phase 14 method](phase14.md) · [Events and exact arguments](../reports/evidence/phase14-reference.json)

| Case | Reports with both neighbours | A3 completions | UDP received/sent | Outcome |
|---|---:|---:|---:|---|
| Verified | 1/1 | 1 | 800/800 | 20.112 ms simulated exchange, 51.376 µs host crypto, then 3.42255 ms RRC |
| Invalid key | 7/7 | 0 | 781/800 | Target rejected requests. Source timed out waiting for a reply. |
| 60 ms one-way delay | 7/7 | 0 | 781/800 | Seven late confirmations were discarded. |

Both withheld cases suffered radio link failure at 6.655036 s and established a new connection on cell 2 at 6.831536 s. A final serving-cell ID alone would misclassify those connections as handovers. Candidate replacement/withdrawal and simultaneous deadline callback orders were exercised in deterministic SAP fixtures. The physical reference observed cell 2 as the preferred target.

## Availability after withholding

The recovery campaign extended the two-cell comparison to 19 seconds. Each of the three arms used 12 matched runs and sent 1,800 packets per run. The gap is the *longest interval between consecutive UDP receptions* in each run; the table summarizes these per-run maxima. [Method](recovery.md) · [Recovery records in the ZIP](../results/runs/recovery-study/runs.csv)

| Arm | A3 completions | Link failures / later cell-2 reconnections | Longest gap, mean ± SD | Mean loss |
|---|---:|---:|---:|---:|
| Verified | 12/12 | 0 / 0 | 21.82 ± 0.00 ms | 0.056% |
| Invalid key | 0/12 | 12 / 12 | 184.32 ± 70.60 ms | 0.958% |
| Held for review | 0/12 | 12 / 12 | 184.32 ± 70.60 ms | 0.958% |

Reconnection followed first failure by 162.75 ± 70.55 ms in both withheld arms. The perfect nine-second delivery observed while withholding was specific to that shorter window.

## Offline machine learning and policy replay

| Study | Inputs and split | Held-out result |
|---|---|---|
| Credential negative control | 36 runs, 164 joined events. One first report per run for modeling. Six RNG groups split 2/2/2 between training, validation and test, 12 first reports each. Four features cover speed, source/target RSRP and target RSRQ. Train-only imputation and validation Brier score selected tree depth. | Prior, Random Forest and XGBoost each had ROC-AUC 0.500, precision 0.667, recall 1.000, F1 0.800 and false-positive rate 1.000. All predicted invalid on 12 test reports (4 valid, 8 invalid). TreeSHAP reconstructed the forest predictions. Isolation Forest flagged 0/4 valid test reports. |
| Synthetic behavior | 32 RNG groups. Four features summarize reporting rate, target switching and signal margin. 256 benign training windows, 192 validation windows, 256 test windows. Weak-target windows appeared only in testing. Threshold calibrated on 128 benign validation windows. | Isolation Forest vs report-count rule had AUC 0.885 vs 0.707 against all benign windows and 0.880 vs 0.446 against benign bursts. They flagged 26/64 vs 5/64 weak-target windows and 0/128 vs 11/128 benign windows. |
| Simulated mobility | 70 valid-credential cases, 1,260 PHY samples. Nine pre-decision times on each of two cells per window. Train/validation/test windows 20/18/32, split by RNG group. Stop-and-go was held out. | AUC was 0.898 for radio-only Isolation Forest, 0.953 with motion and 1.000 for the maximum velocity-change rule. All three flagged 8/8 stop-and-go windows. Benign flags were 2/16, 2/16 and 0/16. Simulator velocity directly exposes abrupt programmed changes. |
| Saved-score policy replay | Precomputed decisions applied to 32 held-out mobility cases per policy. Scores were linked to their input-file hashes. | Verified reference, radio-plus-motion and velocity rule respectively held 0, 11 and 16 cases. A3 completions were 32, 21 and 16. Link failures were 0, 11 and 16. Mean longest UDP gaps were 21.82, 59.95 and 94.32 ms. |

The experiments answer different questions. Radio features did not discriminate credential state under matched conditions. Configured movement can be recognized offline, and withholding on these valid-credential cases reduced service continuity. There is no independently measured attack outcome or demonstrated benefit from online ML admission. [Credential and synthetic methodology](ml-evaluation.md) · [Mobility methodology](mobility-validation.md) · [Negative control](../results/runs/phase7-negative-control.json) · [Synthetic pilot](../results/runs/phase7-behavior-pilot-final.json) · [Mobility evaluation](../results/runs/mobility-pilot.json) · [Policy replay](../results/runs/policy-replay/summary.json)

## Offline post-quantum evaluation

Windows Python 3.11.9, cryptography 50.0.2 and its OpenSSL 4.0.3 backend processed a 64-byte payload. The original benchmark used 10 warm-ups and seven batches of 500 operations. The reported wall times are per-call batch means, with sample SD across batches. HPKE used HKDF-SHA256 and AES-256-GCM with a reused recipient key. Sizes exclude certificates and transport headers. [Protocol](pqc.md) · [Original batch timings, CPU and allocation measurements](../results/runs/phase9-pqc.json)

| HPKE KEM | Encapsulation / envelope bytes | Recipient keygen (µs) | Encrypt + decrypt (µs, mean ± SD) |
|---|---:|---:|---:|
| X25519 | 32 / 112 | 25.1 | 108.5 ± 2.6 |
| ML-KEM-768 | 1,088 / 1,168 | 115.8 | 96.2 ± 1.2 |
| X-Wing hybrid | 1,120 / 1,200 | 146.1 | 182.3 ± 1.2 |

Raw ML-KEM-768 encapsulation plus decapsulation averaged 75.3 µs and produced a 32-byte shared secret. Ed25519 produced a 64-byte signature (25.2 µs sign, 72.2 µs verify). ML-DSA-65 produced a 3,309-byte signature (643.4 µs sign, 121.5 µs verify). Correctness checks covered shared-secret agreement, HPKE context mismatch and signature validation. The radio experiment uses the symmetric overlay. These host timings give no measurement of PQC handover latency.

## Limitations, conclusions and future work

The experiment validates a pre-trigger security decision on the simulator's modeled A3/X2 path. Trusted provisioning, a shared simulator clock, one UE, idealized LOS, and a dedicated control link restrict inference. Cryptographic processing has host cost but no modeled processing delay. Initial attachment and post-failure recovery sit outside the gate. The high-risk score is a test fixture. The 15 dual-neighbour reports come from three matched runs at one geometry, speed and seed. They establish visibility of two candidates at the measurement interface. They do not establish robustness across topologies or independent verification of both candidates.

The project demonstrates credential rejection, request-bound admission and timely cancellation under the tested conditions. The availability measurements show why a withheld handover needs its own outcome measures. The ML controls and PQC benchmarks provide baselines for further study. Claims about field detection, deployment overhead or standards compliance would require different evidence.

**Future work only.** The archived Phase 15 design proposes independent credentials for both targets and a geometry in which a later real nomination can replace a pending candidate. Subsequent possibilities include held-out geometries/seeds, multi-UE contention, authenticated recovery, independent behavioral labels, prospective ML/ranking, inline PQC, conditional handover and O-RAN integration. Development closed before these extensions. [Archived experimental design](future-work/phase15-plan.md)

## Recommended academic report and PowerPoint visuals

| Visual | Where to get it and what to label | Use |
|---|---|---|
| Architecture diagram | Adapt the campaign diagram. Draw stock A3 → SAP gate → policy → RRC and add the optional UDP round trip. Show recorded telemetry feeding offline ML and the dashboard. Draw PQC as a separate benchmark with a local payload and its own JSON output. | Opening slide and methods chapter |
| Matched campaign chart | Use the saved comparison figure. Show 12 runs per arm, nine seconds, and label 152 as repeated credential-invalid nominations. | Main results slide |
| Paired monitor screenshots | Select phase6-verified r001 and r003. Include final cell, packet counts and decision log with all reports shown. | Demo and implementation chapter |
| Phase 14 screenshot | Select verified, report 1. Keep topology, both RSRP indices, transaction ID and completion visible. Pair with timeout and its later connection caption. | Reference scenario slide |
| Two-clock sequence diagram | Draw request TX → target → confirmation RX → gate → RRC. Mark 20.112 ms and 3.42255 ms for Phase 14. In a second lane show the Phase 13 100 ms deadline and 100.112 ms arrival. Put host crypto in a separate annotation. | Protocol/timing slide |
| Recovery chart | Plot per-run maximum UDP reception gaps for the 36 recovery rows. Label the 19 s horizon, link failures and reconnections. | Availability slide |
| ML comparison | Show the negative-control confusion matrix, then a separate grouped chart for mobility AUC and benign flags. Identify synthetic windows and simulator-derived windows on different panels. | ML chapter and one results slide |
| PQC cost and size | Separate axes/panels for envelope bytes and host encrypt-plus-decrypt time. Use the reported batch SD and 64-byte payload. | PQC chapter and slide |
| Reproduction evidence | Capture the 28/28 CTest result and both upstream suite names. Put interpreter versions, source revisions and integrity manifest in the appendix. | Appendix or backup slide |

[Architecture and campaign diagrams](../reports/research-report.md) · [Existing campaign chart](../reports/evidence/comparison.png) · [Dashboard guide](dashboard.md) · [Reproduction instructions](../README.md)


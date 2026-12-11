# SecureAI-HO project progress

Development closed at Phase 14. Entries below are dated engineering checkpoints. Their forward-looking statements describe the project at the time of each entry. See the [final submission summary](final-project-summary.md) for the verified scope and [future work](future-work/phase15-plan.md) for the archived proposal.

## Phase 14 three-gNB reference

The validated simulator and evidence are in `d235e7b`. All 28 CTest cases and both upstream NR handover suites passed. Three matched runs and an independent repeat produced identical simulated fields. All 15 source reports contained both neighbours. Across the three cases, one verified transaction completed handover, seven invalid-key transactions timed out, and seven delayed transactions discarded obsolete confirmations. Both withheld runs later reconnected outside the gate. Dashboard AppTest exercised all three recorded cases, report selection and both existing dashboard views. [Reference method and results](phase14.md)

At checkpoint review, the standalone `experiments/replay_policy.py` and its `experiments/recovery.py` dependency reproduced the saved 32-case offline policy comparison. Both output files matched byte for byte. Commit `290b381` preserves them. Reproduce with `python3 -m experiments.replay_policy --binary PATH_TO_PHASE13_BINARY --data datasets/generated/mobility-pilot --scores results/runs/mobility-pilot.json --output FRESH_DIRECTORY` in Ubuntu from the repository root.

The nested `wirless project/` was a separate dirty checkout at `8a82c3a`. Its replay sources matched the outer versions. It remains intact and locally excluded through the outer checkout's Git info/exclude. A separate root-level file named `replay_policy.py` contained ANSI-colored terminal diff output. The original bytes are preserved locally as `results/runs/checkpoint-recovery-diff.ansi.txt`. Tracked source and research text decoded as UTF-8. The new evidence reader and writer specify UTF-8 explicitly.

The proposed extension with independent credentials for both targets is recorded under [future work](future-work/phase15-plan.md).

## Phase 13 completion

**Complete for the controlled one-UE A3 path.** Local source commit `369530b` contains the asynchronous state machine, A3 observation and RRC integration, shared UDP encoding, regression fixtures and experiment runner. A separate local clone checked out that exact commit detached, built from scratch and returned an empty `git status --porcelain` after testing. The unrelated recovery and offline replay edits and the nested checkout remained in the outer workspace. [Phase 13 implementation, limits and reproduction](phase13.md)

| Check | Verified result |
|---|---|
| Clean project build | 24/24 CTest cases passed, including both callback orders at the exclusive deadline. |
| Upstream | `nr-x2-handover` and `nr-x2-handover-measures` both passed against the pinned libraries. |
| UDP experiment | 12 runs, 48 terminal decisions, four admitted transactions and four matching RRC completions. An authentic reply arriving at 100.112 ms followed the 100 ms source timeout. |
| Historical reference | Re-executed all 60 synchronous campaign runs. All 16 simulation, policy and experiment-design fields matched the committed CSV in every row. Host measurements were excluded from the equality check. |

The evidence CSV is byte-identical to the output from the isolated checkout. Its SHA-256 is `821725f301dcfc76a85db434814dd8b7449958f43493e72a1e3dd5ff949c9a17`. Host crypto and simulated network timing have separate columns. Raw run logs on the verification host are under `~/secureai-ho-toolchain/phase13-clean-results/`. [Per-transaction evidence](../reports/evidence/phase13-transactions.csv)

The next implementation step is a separately scoped Phase 14 reference scenario with a third gNB. First verify that real measurement reports contain two eligible neighbours under a documented topology and movement profile. Further multi-UE concurrency, ranking and ML work depends on that evidence.

## 2026-12-05 repository and environment audit

The audit used the outer workspace on branch `main` at `8a82c3a`. That commit added the standalone UDP experiment after the mobility and recovery studies. The working tree already contained six modified tracked files across the simulator, gate, CMake and recovery runner, plus untracked `security/udp-envelope.h` and `experiments/replay_policy.py`. A separate untracked nested checkout named `wirless project/` reported the same HEAD. All checks below used the outer checkout. This audit added this progress record and preserved the existing source and evidence.

### Environment and regression evidence

| Component | Observed in this audit |
|---|---|
| Simulator | WSL 2, Ubuntu 24.04.5, existing default-profile libraries under `~/secureai-ho-toolchain/ns-3.49/build`. ns-3 HEAD `418210e8914e9f6bcb5cddbcc94a2cecb7853b68`, NR HEAD `1205eefe82a7d66400ac6aafddef2f94a42dcd15`. Both upstream tracked trees had empty diffs in Git status. |
| Linux tools | GCC 13.3.0, CMake 3.28.3, Ninja 1.11.1, Python 3.12.3, OpenSSL 3.0.13, GNU time available. |
| Windows tools | Default shell Python 3.14.4. Project ML environment Python 3.11.9, scikit-learn 1.7.2, XGBoost 3.0.5, SHAP 0.49.1. Separate environments supplied Streamlit 1.67.0 and cryptography 50.0.2 with OpenSSL 4.0.3. |
| Build | Fresh project CMake/Ninja build against the existing upstream libraries. Executable SHA-256 `068b02c7d7d1f69250337998871ecccb36d815a7b0049f0feb20e835d4c136bc`. The original 5G-LENA suites `nr-x2-handover` and `nr-x2-handover-measures` also passed against the installed simulator. Raw CTest output in WSL `/tmp/secureai-audit-b71c/Testing/Temporary/LastTest.log` is transient and subsequent CTest invocations can replace it. |
| Gate and policy | **15/15 CTest cases passed**. Coverage includes the HKDF-SHA256 and AES-256-GCM endpoints, request-bound confirmation, sequence, freshness, defensive fixtures, policy ordering, synchronous secure handover, standalone UDP and four integrated UDP scenarios. Missing credentials and invalid keys block the synchronous gate. The low-risk fixture preserves the crypto veto. |

The committed README, reproduction guide and security transport guide describe the committed implementation. Reproducing the four additional cases requires the local edits and shared envelope header. CMake expects the pinned default-profile library names and needs an explicit `NS3_BUILD` for simulator tests. The matched runner calls Linux `/usr/bin/time`. Run the mobility collector as `python3 -m datasets.collect_mobility` from the root. Direct file invocation failed to resolve the local package. The reproduction guide's example output paths are already occupied here. Existing runners expect fresh paths.

To repeat the audit build and inspect the four integrated cases, run from the outer repository root in Ubuntu Bash.

```bash
audit_build=$(mktemp -d)
CXX=g++-13 cmake -S security -B "$audit_build" -G Ninja \
  -DNS3_BUILD="$HOME/secureai-ho-toolchain/ns-3.49/build"
cmake --build "$audit_build" -j 4
ctest --test-dir "$audit_build" --output-on-failure
ctest --test-dir "$audit_build" -V -R '^a3-network-'
```

The campaign command is `python3 -m experiments.evaluate --binary "$audit_build/secureai-ho-secure" --output "$audit_build/matched"`. The audited CSV and JSON outputs are under `/tmp/secureai-audit-b71c/` in WSL. Git tracks the original campaign snapshot in [reports/evidence](../reports/evidence). The datasets, offline model outputs, recovery and policy replay artifacts live in ignored output directories on this machine.

### What the asynchronous prototype currently does

The source gate defers its SAP call and exchanges protected messages via two UDP proxies on a dedicated 10 Mbps simulated point-to-point link. At confirmation it checks the request sequence, source cell, RNTI, UE RRC state and nomination age. Only the allow disposition forwards the request. This is experimental signaling on a separate modeled link. The synchronous path remains the reference for the published campaign.

| Integrated fixture | Fresh trace | RRC starts / completions |
|---|---|---:|
| Timely confirmation | Allowed at 20.112 ms elapsed | 1 / 1 |
| Late confirmation | Five 100 ms timeouts | 0 / 0 |
| Candidate validity set to 10 ms | Five stale dispositions at 20.112 ms | 0 / 0 |
| Mismatched key | Target supplied no valid confirmation. Five 100 ms timeouts at source | 0 / 0 |

The standalone 10 ms one-way fixture observed request arrival at 10.056 ms, confirmation at 20.112 ms and 140 total link bytes. In the integrated path, crypto consumes host time and only the network advances the simulation clock. The asynchronous logger omits host crypto timings. The existing negative CTest assertions inspect RRC outcomes and aggregate disposition, so the reason-specific traces above provide additional evidence.

### Campaign reproduction and offline analyses

The audit reran all 60 original matched simulations with the new executable. All 16 design, simulated and policy columns matched the committed CSV row for row. Stock A3 and the synchronous verified overlay each completed 12/12 with 3.53455 ms mean RRC latency and 0.125% mean UDP loss. The two credential-failure arms rejected 76 nominations each, and the high-risk arm withheld 76 for review. Repeated nominations belong to the same runs. The synchronous verified host measurement was **42.36 ± 19.11 µs** (mean and sample SD across 12 run means), compared with the historical **29.98 ± 1.85 µs**. Other audit work overlapped this run. These timing samples cannot support a performance regression claim.

Fresh data generation produced 36 runs and 164 joined measurement/outcome rows. All three CSVs matched the retained dataset byte for byte. The separate mobility collector regenerated 70 windows and 1260 PHY rows. Both mobility CSVs matched byte for byte. The model evaluations below used the retained copies.

The 36-run, 19 s recovery campaign also reproduced its retained CSV byte for byte. All 24 withheld runs experienced link failure and reconnected to cell 2 outside the gate. The mean largest UDP reception gap was 184.32 ms in each withheld arm and 21.82 ms in the verified arm. All 12 verified runs completed A3 transfer without link failure.

* The grouped first-report negative control reran on the retained data. Prior, Random Forest and XGBoost each obtained ROC-AUC 0.500 and FPR 1.000 at the evaluated threshold. TreeSHAP is computed for the forest. Follow-up reports depend on earlier gate decisions.
* The synthetic Isolation Forest rerun produced ROC-AUC 0.885 against all benign windows and 0.880 against benign bursts. The ns-3 mobility evaluation reran on the retained pre-decision samples and yielded 0.898 for radio alone, 0.953 with motion and 1.000 for maximum velocity change. Simulator velocity directly exposes the configured profile changes. These labels describe movement.
* The untracked replay runner verifies score input hashes and applies precomputed hold decisions to matched runs. Its retained 32-case summary records link failures in 11 radio-and-motion holds and 16 rule-based holds, versus zero for the verified reference. The stored score file matches the replay summary's digest. This audit inspected that evidence. Prospective inference and independent security outcome labels remain open.
* A short PQC correctness benchmark (two batches of five) passed HPKE and signature checks. X25519, ML-KEM-768 and X-Wing envelopes had 112, 1168 and 1200 bytes respectively. Ed25519 and ML-DSA-65 signatures had 64 and 3309 bytes. Full historical microbenchmark timings are host-specific. ML-KEM establishes key material and the benchmark uses AES-GCM for payload encryption.
* Streamlit AppTest rendered both the simulation replay and research results views with retained artifacts. The defense Q&A predates the ns-3 mobility evaluation and its statement about unmeasured simulator telemetry needs revision when the defense materials are next updated.

### Architectural and research limits

The async state is one optional transaction shared by the scenario. A pending request suppresses further nominations without recording whether they duplicate or supersede it. Admission checks elapsed age and RRC context. A subsequent radio withdrawal or change of preferred target has no explicit invalidation path. The pinned A3 implementation forwards one best neighbour via `TriggerHandover`. There is no tested multi-cell ranking or concurrent multi-UE admission. The phase 6 dataset's join on equal measurement/decision time and target assumes synchronous decisions and cannot represent the delayed path reliably.

The pinned `NrA3RsrpHandoverAlgorithm::DoReportUeMeas` sees the neighbour list before choosing one target. Its configured report interval is 1024 ms and `reportOnLeave` is false. Silence during a 100 ms confirmation window provides no affirmative measurement of continuing eligibility. An experimental validity check needs a stated observation source and freshness bound.

The security model assumes in-process pre-provisioned shared roots. Initial attachment and post-failure reconnection are outside the A3 gate. The topology has two gNBs and one UE, with repeated nominations per run. The matched campaign uses one seed with six RNG runs at two speeds. Independent deployment evidence, recovery enforcement, inline PQC, and a validated ML admission policy remain open. Multi-UE traffic and load sensitivity also remain unmeasured.

### Next single implementation step

Complete candidate invalidation in the existing asynchronous A3 prototype for **one UE**. Give each pending nomination a stable transaction identifier and generation tied to the UE, serving context and target. Use the pinned measurement and RRC callbacks to record the latest available evidence and invalidate a superseded nomination or disconnected context. Specify what evidence the simulator supplies for withdrawal. Keep the existing age bound where fresh measurements are unavailable.

Accept this change when a repeated identical nomination yields one transaction, a superseding or withdrawn nomination prevents its old confirmation from starting RRC, a confirmation at/after the deadline cannot admit, and one timely verified current nomination starts exactly one handover. Test both event orders at the deadline. Trace transaction identity, target verdict, source disposition, simulated elapsed time and host crypto time separately. Retain the existing 15 cases. This isolates the decision contract before extending topology or studying new policies.

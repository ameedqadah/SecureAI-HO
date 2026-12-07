# Three-gNB reference scenario

This opt-in scenario tests whether the pinned NR RRC implementation delivers two radio-eligible neighbours together to the source A3 algorithm. A UE attaches explicitly to gNB 1 and moves east at 10 m/s from (100, 0, 1.5) m. The three gNBs are at (-320, 0, 10), (150, 12, 10) and (128, -12, 10) m. The reference uses seed 1, run 1, a 9 s window, the existing 3.5 GHz UMi LOS configuration, 1.5 dB hysteresis and 128 ms time-to-trigger. All three cases use the same topology and movement.

The observer reads the native neighbour list at the source measurement SAP for its configured A3 measurement IDs. Each recorded row has a positive RSRP range index, belongs to a neighbour and passes the pinned profile's default zero range floors. The native neighbour check accepts these cell IDs. Stock A3 selects the strongest eligible report entry. Radio eligibility and possession of a valid credential are separate requirements. The experimental source gate has a credential relationship with cell 2 in the verified case. Cell 3 is an independently measured, unprovisioned neighbour. This reference does not perform alternative-target ranking.

At 0.328001 s, report 1 included cells 2 and 3 with RSRP indices 83 and 73. The serving index was 61. The UE was at (103.28, 0) m. The first trial geometry yielded only one reported neighbour despite three PHY observations. The published geometry intentionally puts the attached UE in overlapping target coverage. It is a reference for interface validation and has no claim to representative field coverage.

## Recorded outcomes

| Recorded case | Reports containing both neighbours | A3 starts / completions | UDP received / sent |
|---|---:|---:|---:|
| Verified | 1 of 1 | 1 / 1 | 800 / 800 |
| Invalid key | 7 of 7 | 0 / 0 | 781 / 800 |
| 60 ms one-way delay | 7 of 7 | 0 / 0 | 781 / 800 |

The verified exchange took 20.112 ms of simulated time and 51.376 µs of host crypto time in the saved run. RRC latency was 3.42255 ms. Both denied runs experienced link failure at 6.655036 s and established a new connection on cell 2 at 6.831536 s. The trace records seven discarded late confirmations in the delay case. The target rejected each mismatched-key request and sent no confirmation in the invalid-key case.

## Reproduce in Ubuntu

The Phase 14 binary also reproduced all 60 synchronous campaign rows on their 16 non-host columns and all 48 Phase 13 transaction rows from 12 runs after excluding the build hash and host timing. The reference suite and original evidence remain available for future comparisons.

Run from the repository root against the existing pinned simulator libraries. The collector requires a fresh output path.

```bash
build="$HOME/secureai-ho-toolchain/phase14-build"
cmake -S security -B "$build" -G Ninja -DCMAKE_CXX_COMPILER=g++-13 \
  -DNS3_BUILD="$HOME/secureai-ho-toolchain/ns-3.49/build"
cmake --build "$build" -j 4
ctest --test-dir "$build" --output-on-failure
python3 -m experiments.phase14 --binary "$build/secureai-ho-secure" \
  --output "$build/reference-repeat.json"
```

The collector checks same-report membership, selected target, per-run transaction IDs, credential rejection, late confirmation handling, and RRC outcomes. Compare simulated fields across repeats. Host cryptographic times vary. The artifact includes the binary SHA-256, arguments, topology, UE positions sampled at reports, exchange events, decisions, connections and traffic counts. Select **Three-gNB reference** in the dashboard to inspect it. [Recorded reference](../reports/evidence/phase14-reference.json)

The deterministic two-neighbour SAP fixture changes which reported neighbour is strongest, repeats a nomination, withdraws the candidate and delivers obsolete protected confirmations. The physical reference runs independently test actual reports and UDP exchanges. They do not establish that every fixture transition arose naturally during the nine-second movement. The dedicated proxy link and initial attachment/recovery exclusions from Phase 13 still apply.

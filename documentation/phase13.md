# Phase 13 — Integrated asynchronous A3 transport

The source A3 gate in the two-cell, one-UE scenario can now wait for mutual verification over simulated UDP. Enable it with `--handover=secure --networkAuth=1`. The existing decision policy retains its cryptographic veto and risk review. The original matched campaign still uses synchronous verification.

## When a handover can start

| Observation at the gate | Effect |
|---|---|
| Stock A3 nominates a target | Allocate a transaction, check the source context and provisioned target, and send a protected request. |
| Same RNTI and target nominated during the valid pending interval | Reuse the pending transaction. The original age and deadline still apply. |
| New target or serving identity nominated | Retire the old transaction before evaluating the new one. An unprovisioned replacement is rejected. |
| Relevant A3 report yields no eligible target | Withdraw the pending candidate for that RNTI. Unrelated measurement identities are ignored. |
| UE RRC leaves normal connected state | Invalidate pending verification immediately. Reconnecting with the same RNTI cannot revive that transaction. |
| Confirmation arrives | Check ID, absolute simulation deadline, bound source context, candidate age, direction-specific authentication and expected request sequence. Apply the policy and consume the transaction before dispatch. |
| Deadline callback fires or a confirmation arrives at exactly 100 ms | Reject once. The timeout is exclusive and the configurable candidate age limit is inclusive. A later packet is still traced. |

The pinned NR implementation removes leaving cells from its triggered list before sending a leave report. The asynchronous mode requests these reports. The gate observes the stock algorithm's decision on each relevant report and rechecks the UE's source cell, RNTI and RRC state at confirmation. Freshness means the latest observed A3 nomination is still current within the configured validity interval. Measurement reporting, hysteresis and time-to-trigger limit how quickly a change in the physical channel becomes observable. The default validity and hard deadline are both 100 ms.

## Transaction identity and timing

Transaction IDs increase within a simulation run and source gate. Use the experiment case and transaction ID together when joining runs. `candidate_nomination`, `auth_exchange`, `network_auth`, `security_decision`, `handover_start` and `handover_complete` carry the ID on the asynchronous path. Duplicate nominations share the original ID. Each direction uses a 40-byte UDP payload. An ns-3 packet tag carries the ID as simulator metadata. The encrypted request binds the transaction ID and RNTI, the per-link keys bind the identities, and the confirmation authenticates the originating request sequence. A matching packet tag alone cannot authorize a transfer.

The source and target run on two UDP proxies with a dedicated 10 Mbps point-to-point link. `auth_exchange.time_ns` records packet-stage times. Subtract request transmit from confirmation receive to measure the simulated round trip, including late arrivals. `network_auth.elapsed_us` measures nomination to terminal disposition. `security_decision.verification_host_us` sums elapsed host time around the endpoint seal/verify calls for that transaction up to its decision. Stage records retain individual timings. Host execution, policy evaluation and console logging add no simulated processing delay. RRC latency starts after the allow decision and is reported independently.

## Reproduction

Use Ubuntu Bash from the repository root with the pinned simulator already built. Choose a fresh experiment output directory on every run.

```bash
toolchain="$HOME/secureai-ho-toolchain"
build="$toolchain/phase13-clean-build"
cmake -S security -B "$build" -G Ninja -DCMAKE_CXX_COMPILER=g++-13 \
  -DNS3_BUILD="$toolchain/ns-3.49/build"
cmake --build "$build" -j 4
ctest --test-dir "$build" --output-on-failure
"$build/secureai-ho-secure" --handover=secure --networkAuth=1
python3 -m experiments.phase13 --binary "$build/secureai-ho-secure" \
  --output "$toolchain/phase13-new-results"
```

The runner stores a raw trace for each run and joins the events into `transactions.csv`. It checks terminal reasons, packet arrivals, host timing and one-to-one RRC outcomes for each admitted ID. The scheduler fixtures drive the real A3 measurement SAP and endpoint cryptography with controlled events and a counting RRC SAP. The full network scenarios exercise real UDP sockets and simulated NR RRC. Supersession uses an unprovisioned alternative identity in a fixture. The radio topology still has two cells.

## Observed results

The clean checkout at `369530b` passed all 24 CTest cases. Both pinned upstream handover suites passed. The campaign used RNG seeds 1 and 2, run number 1, a speed of 10 m/s and a 9 s horizon. Each row covers two simulations. Repeated A3 reports after withholding account for the larger transaction counts. [Per-transaction measurements](../reports/evidence/phase13-transactions.csv)

| Case | Transactions | Measured UDP RTT | Decision time | RRC completions | Host crypto mean per transaction |
|---|---:|---:|---:|---:|---:|
| Valid, 10 ms one way | 2 | 20.112 ms | 20.112 ms | 2 | 49.25 µs |
| Valid, 49 ms one way | 2 | 98.112 ms | 98.112 ms | 2 | 66.60 µs |
| Valid, 50 ms one way | 11 | 100.112 ms | 100 ms timeout | 0 | 39.76 µs |
| 10 ms candidate age limit, 10 ms one way | 11 | 20.112 ms | 20.112 ms stale | 0 | 33.43 µs |
| Mismatched key, 10 ms one way | 11 | No reply | 100 ms timeout | 0 | 33.75 µs |
| Verified high-risk fixture, 10 ms one way | 11 | 20.112 ms | 20.112 ms review | 0 | 53.07 µs |

RRC start-to-completion latency was 3.42255 ms in both 10 ms admitted runs and 5.42255 ms in both 49 ms admitted runs. The 50 ms propagation case illustrates the separate clocks especially clearly. The source timed out at exactly 100 ms, then recorded the arriving confirmation 112 µs later. All 48 transactions had exactly one terminal decision. The four admissions each had one matching RRC start and completion. Host timings depend on the machine and on which cryptographic operations each case reached.

The exchange is an experimental simulator protocol. The trusted provisioner, shared simulation clock and dedicated control link limit inference about real signaling, service availability and 3GPP procedures. Initial attachment and recovery connections remain outside this gate.

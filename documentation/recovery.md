# Recovery after a withheld handover

The 9 s campaign ended while the withheld UE still received UDP from cell 1. This follow-up extends the same two-cell setup to 19 s to observe the consequences of continued movement. The [runner](../experiments/recovery.py) compares a verified transfer, an invalid-key denial and a verified candidate held for review. Each condition uses the same six RNG groups and two speeds of 10 and 12 m/s.

With `--observeRecovery=1`, the simulator records:

- The initial and later RRC `ConnectionEstablished` events.
- Each RRC `RadioLinkFailure` event, with the cell and exact simulation time.
- Handover starts and successful completions as separate events.
- The longest observed interval between consecutive UDP receptions, plus the reception interval that contains the first radio link failure when both endpoints are observed.

The source gate still controls the A3 SAP call. Reconnection is recorded by the original ns-3 RRC stack. A connection to a different cell following radio link failure is counted separately from an A3 handover. The maximum UDP interval excludes time before the first received packet and after the last received packet.

## Observed results

| Case | A3 completions | Runs with link failure | Runs reconnecting to cell 2 after failure | Longest UDP gap, mean ± SD | Mean packet loss |
|---|---:|---:|---:|---:|---:|
| Verified transfer | 12/12 | 0/12 | 0/12 | 21.82 ± 0.00 ms | 0.056% |
| Invalid key | 0/12 | 12/12 | 12/12 | 184.32 ± 70.60 ms | 0.958% |
| Held for review | 0/12 | 12/12 | 12/12 | 184.32 ± 70.60 ms | 0.958% |

The invalid-key and review arms each logged 91 gate decisions and matched on post-failure connection time, packet counts and UDP gaps in every paired run. Both arms reconnected 162.75 ± 70.55 ms after the first link failure. All eight baseline CTest suites passed after the trace extension.

The measured result shows an availability tradeoff in this scenario. Withholding a transfer prevents A3 from starting, but continued movement can still lead to link failure and a new connection outside that gate. The 9 s packet-delivery result measures the shorter window. The follow-up supplies evidence about this modeled RRC recovery path and does not assess standardized cellular security or the effect of an ML policy.

## Reproduce in Ubuntu Bash

Rebuild from the [security guide](security.md), then run from the repository root:

```bash
python3 -m experiments.recovery \
  --binary "$HOME/secureai-ho-toolchain/security-build/secureai-ho-secure" \
  --output results/runs/recovery-study
```

Use a fresh output directory. The runner expects 1,800 transmitted UDP packets per run and checks event counters against the simulator summaries. It writes one row per run to `runs.csv` and aggregates to `summary.json`.

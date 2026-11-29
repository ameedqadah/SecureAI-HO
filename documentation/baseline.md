# Phase 2 NR baseline

The [baseline scenario](../simulation/secureai-ho-baseline.cc) uses two fixed gNBs 250 m apart and one UE starting 20 m from the source along the x axis. The UE moves at a constant configurable speed. Both cells use a single 20 MHz bandwidth part at 3.5 GHz, numerology 1, a fixed TDD pattern, and a 3GPP UMi line-of-sight channel without shadowing. This geometry and radio configuration provide a controlled connectivity check.

The simulated EPC connects a remote host to the UE. The remote host starts transmitting 512-byte UDP packets every 10 ms at simulation time 0.5 s. Traffic stops at 2.5 s and the simulation ends at 3 s. The handover algorithm is disabled for this phase. The UE initiates attachment to the first cell.

## Running in Ubuntu Bash

Start from the repository root and use the simulator built in [Phase 1](environment.md). The link keeps the source under Git in the project workspace. Create it once in a fresh simulator checkout.

```bash
ln -s -- "$(realpath simulation/secureai-ho-baseline.cc)" \
  "$HOME/secureai-ho-toolchain/ns-3.49/scratch/secureai-ho-baseline.cc"
cd "$HOME/secureai-ho-toolchain/ns-3.49"
./ns3 run secureai-ho-baseline
./ns3 run secureai-ho-baseline -- --speedMps=30 --run=2
```

Expected output is an `rrc_connection` line with the attachment time and cell ID, followed by a `baseline` line with the RNG seed and run, UE positions, and application-level TX and RX packet counts. The program exits unsuccessfully if the RRC connection, movement, or packet checks fail.

## Observed results

| Seed | Run | Speed (m/s) | UE final x (m) | RRC cell ID | UDP TX | UDP RX |
|---|---|---|---|---|---|---|
| 1 | 1 | 10 | 50 | 1 | 200 | 200 |
| 1 | 2 | 30 | 110 | 1 | 200 | 200 |
| 1 | 1 | 0 | 20 | 1 | 200 | 200 |

All three runs recorded RRC connection establishment at 0.0315357 s. Repeating the default configuration produced identical output. A speed of 31 m/s exited with code 2 and a diagnostic. These results cover connectivity and movement under the selected radio conditions.

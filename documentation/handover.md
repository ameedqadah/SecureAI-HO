# Phase 3 measurement-driven NR handover

The [NR baseline](../simulation/secureai-ho-baseline.cc) adds two modes with X2 configured between the gNBs. Both use A3-RSRP hysteresis of 1.5 dB and a 128 ms time-to-trigger. Both run for 9 s and send 800 UDP packets at 10 ms intervals from 0.5 s. The default connectivity mode keeps its Phase 2 configuration.

In `a3-reject` the native A3 algorithm applies a deliberately strict `MinTargetRsrpDbm` of −44 dBm before its `TriggerHandover` call. The matched `a3` run uses the default floor. The program checks whether the source received a measurement report containing the target, whether UE RRC started or completed handover, the final serving cell, and UDP receptions after completion while the target served the UE. The recorded RRC latency spans the UE's `HandoverStart` and `HandoverEndOk` events.

## Reproduce in Ubuntu Bash

Set up the scratch link using the [baseline guide](baseline.md).

```bash
cd "$HOME/secureai-ho-toolchain/ns-3.49"
./ns3 run secureai-ho-baseline -- --handover=a3
./ns3 run --no-build secureai-ho-baseline -- --handover=a3-reject
./ns3 run --no-build secureai-ho-baseline -- --handover=a3 --run=2
./ns3 run --no-build secureai-ho-baseline
```

## Observed acceptance results

All A3 runs used seed 1 and a UE speed of 10 m/s.

| Mode | Run | Target reports | Starts / completions | Final cell | UDP RX / TX | RX after completion |
|---|---|---:|---:|---:|---:|---:|
| A3 | 1 | 1 | 1 / 1 | 2 | 799 / 800 | 436 |
| A3 with strict floor | 1 | 5 | 0 / 0 | 1 | 800 / 800 | 0 |
| A3 | 2 | 1 | 1 / 1 | 2 | 799 / 800 | 576 |

The two successful runs started handover at 4.128 s and 2.728 s, respectively. Both recorded 3.53455 ms of UE RRC handover latency. The default connectivity regression received 200 of 200 packets on cell 1.

The veto check uses a 9 s observation window. An exploratory 19 s run with the strict floor recorded zero handover starts and a later RRC connection establishment on cell 2 at 11.8715 s. Future trials should track reconnection separately and define whether the experimental security policy applies to that path. The verified pre-trigger gate is an RSRP policy provided by 5G-LENA. Integration of a custom authentication decision remains Phase 4 work.

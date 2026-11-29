# Phase 11 matched simulator evaluation

The [campaign runner](../experiments/evaluate.py) compares stock A3, a verified cryptographic overlay, missing credentials, mismatched credentials, and a verified request with a fixed high-risk test input. Each arm uses the same six RNG runs at 10 and 12 m/s with seed 1 and a 9 s observation window. This gives 12 runs per arm. The high-risk input tests the decision path. The Phase 7 models remain offline.

## Measurements

- UE RRC latency spans `HandoverStart` to `HandoverEndOk`. A withheld request has no latency observation. The completion count is reported separately.
- UDP loss uses `(sent − received) / sent`. Payload goodput uses the received packet count, 512 bytes per packet, and the eight-second traffic window.
- Verification duration is monotonic host elapsed time around the in-process credential lookup and exchange. It excludes key provisioning and the risk policy. The simulator does not add it to simulation time.
- GNU `time` records user plus system CPU seconds and peak process RSS in KiB. These measures include the simulator and runtime. CPU and RSS differences are sensitive to host noise.
- The overlay exchanges two in-memory envelopes. Each contains 40 bytes of defined fields, so a successful exchange would have 80 bytes of fields before framing. There is no on-wire serialization or load measurement for those messages.

The report includes per-arm means and sample standard deviations. It averages the two speed-level differences within each RNG group before bootstrapping 5,000 resamples of the six independent groups. The percentile interval is descriptive for this campaign. A degenerate interval reflects identical observed differences at logged precision.

## Observed results

| Arm | Completed runs | Gate dispositions | UE RRC latency mean (ms) | UDP loss mean | UDP payload goodput mean (Mbps) |
|---|---:|---|---:|---:|---:|
| Stock A3 | 12/12 | Stock radio policy | 3.53455 | 0.125% | 0.409088 |
| Verified overlay | 12/12 | 12 allow | 3.53455 | 0.125% | 0.409088 |
| Missing credential | 0/12 | 76 reject | — | 0% | 0.409600 |
| Invalid credential | 0/12 | 76 reject | — | 0% | 0.409600 |
| High-risk fixture | 0/12 | 76 review | — | 0% | 0.409600 |

Packet loss and successful RRC latency had zero within-arm sample standard deviation at logged precision. The paired overlay-minus-stock differences were zero for RRC latency, packet loss and goodput. Withholding a transfer kept the UE connected to the source under the selected radio conditions for nine seconds. The observations cover the specified window and offer no estimate of service quality after further movement.

The verified exchange took 29.98 ± 1.85 µs of host elapsed time. Paired host CPU usage differed by −0.015 s per run, with a descriptive 95% interval of [−0.038, 0.006] s. Paired peak RSS differed by +2,820 KiB, with an interval of [2,763, 2,881] KiB. RSS includes the full process and cryptographic library state.

The gate denied 152/152 credential-invalid requests, which include repeated reports from the same runs. It allowed 12/12 credential-valid attempts in the score-free arm. These are counts for controlled fixtures. The high-risk review counts refer to a fixed test input. The campaign cannot estimate incremental benefit from an ML policy or assess real-world attack detection.

## Reproduce

Build the instrumented simulator with the [security guide](security.md). In Ubuntu Bash, from the repository root:

```bash
python3 -m experiments.evaluate \
  --binary "$HOME/secureai-ho-toolchain/security-build/secureai-ho-secure" \
  --output results/runs/phase11-final
```

Use a fresh output directory. Expect six progress lines, then `runs.csv` and `summary.json` with 60 observations. The command uses Python 3.12 and GNU `time` at `/usr/bin/time`.

The [figure script](../experiments/plot.py) was exercised with Windows Python 3.14 and Matplotlib 3.10.8. In Windows PowerShell, from the repository root:

```powershell
py -3.14 -m experiments.plot results/runs/phase11-final/summary.json results/runs/phase11-final/comparison.png
```

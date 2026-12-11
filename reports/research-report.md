# SecureAI-HO

This report focuses on the historical matched campaign. The [final Phase 14 summary](../documentation/final-project-summary.md) also covers the integrated UDP experiments, three-cell reference, offline policy replay and submission verification.

## Experimental security for measurement-driven 5G NR handover

### Abstract

SecureAI-HO adds mutual credential verification and a policy gate to the A3 handover selection path in ns-3 and 5G-LENA. An evaluation of 60 matched runs compared stock A3, the verified overlay, two credential-failure scenarios, and a high-risk review fixture. Stock A3 and the verified overlay each completed 12 of 12 handovers with 3.535 ms of simulated RRC latency and 0.125% UDP packet loss. The overlay blocked all 152 credential-invalid candidate events. Verification took 29.98 ± 1.85 µs of host elapsed time and was performed outside the simulator's time model. An offline negative control found that first-report radio measurements could not distinguish credential validity. A second offline experiment evaluated anomaly scoring on independently defined synthetic mobility windows. The study establishes reproducible behavior for the implemented gate and identifies the additional telemetry needed to test whether ML improves handover decisions.

## 1. Research questions

1. Can a pre-handover policy reject invalid credentials while admitting verified candidates under matched simulated radio conditions?
2. What differences in RRC timing, UDP delivery and host resource usage are observable in the selected simulation?
3. Do first-report radio features distinguish credential validity, and can an offline anomaly pipeline recognize a held-out synthetic behavior family?

3GPP defines NR RRC mobility and a security architecture with handover key handling and security context management. Prior formal analysis studies security goals under different trust and channel assumptions. This project tests a separate policy gate inside the simulator's modeled X2 path. Its contributions are a working pre-trigger adapter, paired radio experiments with separately measured host processing, and explicit negative controls for the ML feature set. [3GPP TS 38.331 Release 18](https://www.etsi.org/deliver/etsi_ts/138300_138399/138331/18.06.00_60/ts_138331v180600p.pdf) · [3GPP TS 33.501 Release 18](https://www.etsi.org/deliver/etsi_ts/133500_133599/133501/18.05.00_60/ts_133501v180500p.pdf) · [Peltonen, Sasse and Basin, WiSec 2021](https://doi.org/10.1145/3448300.3467823)

## 2. System architecture

```mermaid
flowchart LR
    UE[Mobile UE] -->|Radio measurement report| A3[5G-LENA A3 target selection]
    A3 -->|Candidate gNB| Verify[Experimental mutual verification]
    Verify --> Policy[Decision engine]
    Policy -->|Allow| RRC[gNB RRC handover]
    Policy -->|Reject or review| Withhold[Withhold candidate]
    A3 --> Data[Recorded event data]
    Policy --> Data
    RRC --> Data
    Data --> ML[Offline ML evaluation]
    Data --> UI[Streamlit replay]
    ML --> UI
```

The simulator uses two gNBs on 3.5 GHz, one mobile UE and traffic from a remote host through the modeled EPC. Stock A3 nominates a target from measurement reports. A project-owned SAP adapter receives the nomination and calls gNB RRC only when the decision engine allows it. The evaluation uses the simulator APIs and test baseline described by CTTC. [5G-LENA reference](https://cttc-lena.gitlab.io/nr/html/) · [Upstream handover tests](https://cttc-lena.gitlab.io/nr/html/group__test.html)

The modeled UE and target receive a fresh shared root in each simulation. HKDF-SHA256 derives directional keys bound to the protocol version and link identities. AES-256-GCM protects the request and its confirmation. Each direction uses a sequence-based IV under its own key, and the receiver advances the accepted sequence only after checking the tag, freshness and expected context. The target confirms the request sequence. The simulator assumes a trusted local provisioner and performs the exchange in one process. [RFC 5869](https://datatracker.ietf.org/doc/rfc5869/) · [NIST SP 800-38D](https://csrc.nist.gov/pubs/sp/800/38/d/final)

Failed verification always rejects. A verified request without a score is allowed. The 0.9 test fixture exercises the review path, which withholds the candidate before RRC starts. The policy does not select a replacement gNB.

## 3. Experimental method

```mermaid
flowchart LR
    G[Six RNG groups] --> S[Two speed settings]
    S --> A[Five matched policy arms]
    A --> C[60 runs of nine seconds]
    C --> M[RRC, UDP, decisions and host counters]
    M --> P[Paired differences by RNG group]
    P --> B[Descriptive bootstrap intervals]
```

Each arm uses the same six RNG runs at 10 and 12 m/s, a 9 s observation window, and an eight-second UDP traffic window. The two speed-level differences are averaged within each RNG group before a 5,000-resample percentile bootstrap. RRC latency spans UE `HandoverStart` through `HandoverEndOk`. A withheld candidate has no latency observation. Host verification timing excludes provisioning and policy evaluation. The experiment logs packet loss, goodput, process CPU time and peak RSS. [Campaign method and commands](../documentation/evaluation.md)

## 4. Results

| Arm | Completed runs | Gate events | Mean RRC latency | Mean UDP loss |
|---|---:|---|---:|---:|
| Stock A3 | 12/12 | Stock radio policy | 3.535 ms | 0.125% |
| Verified overlay | 12/12 | 12 allowed | 3.535 ms | 0.125% |
| Missing credentials | 0/12 | 76 rejected | — | 0% |
| Mismatched credentials | 0/12 | 76 rejected | — | 0% |
| High-risk fixture | 0/12 | 76 held for review | — | 0% |

![Observed handover completions and UDP loss](evidence/comparison.png)

The zero paired difference in RRC latency and UDP loss held at logged precision across the selected groups. The simulator performs the security exchange without advancing simulated time. The verified overlay's separate host verification time was 29.98 ± 1.85 µs. Paired process CPU time differed by −0.015 s per run, with a descriptive interval of [−0.038, 0.006] s. Peak RSS differed by +2,820 KiB, with an interval of [2,763, 2,881] KiB. The three withheld-transfer arms continued to receive traffic from the source during the observation window. The 152 rejected events include repeated reports from the same runs. [Per-run observations](evidence/runs.csv) · [Machine-readable statistics](evidence/summary.json)

### Offline machine learning

The telemetry dataset contains 164 reports from 36 runs. All 12 matched first-report groups had identical radio measurements across credential conditions. Random Forest, XGBoost and a class-prior baseline each reached ROC-AUC 0.500 on 12 held-out first reports. At threshold 0.5, they classified all four valid test examples as invalid. The result rules out the tested first-report feature set as a basis for the credential decision under this design.

The synthetic behavior pilot trained Isolation Forest on benign windows and held out the weak-target family. Against benign bursts with the same report-count distribution, its ROC-AUC was 0.880 versus 0.446 for a count-only baseline. The calibrated threshold flagged 26 of 64 weak-target windows and zero of 128 benign windows. Those outcomes depend on the generator's distributions. Both models remain offline. [ML evaluation and SHAP checks](../documentation/ml-evaluation.md)

### Post-quantum feasibility

The standalone HPKE comparison produced 112-byte X25519, 1,168-byte ML-KEM-768 and 1,200-byte X-Wing envelopes for a 64-byte payload. ML-DSA-65 produced a 3,309-byte signature compared with 64 bytes for Ed25519. These are local library measurements, independent of the A3 overlay. [Microbenchmark](../documentation/pqc.md) · [NIST FIPS 203](https://csrc.nist.gov/pubs/fips/203/final) · [NIST FIPS 204](https://csrc.nist.gov/pubs/fips/204/final)

## 5. Limitations and conclusion

The campaign covers two cells, one UE, a fixed nine-second horizon and modeled line-of-sight conditions. The security layer checks the A3-triggered transfer path. Initial attachment, reconnection, radio link failure recovery and production 5G core behavior sit outside that gate. Longer runs can reconnect after a denied transfer, as demonstrated in Phase 3. The experiment does not model a network exchange for the overlay or validate field attacks. The bootstrap quantifies variation over this small set of simulated groups.

A separate 19 s campaign reproduced this limitation. All 24 runs withheld for an invalid key or review experienced a link failure and later established a new RRC connection on cell 2, without an A3 handover. The mean largest UDP reception gap was 184.32 ms in both withheld arms and 21.82 ms in the verified arm. [Extended recovery campaign](../documentation/recovery.md)

Under the tested conditions, the implemented gate retained the stock A3 completion and UDP outcomes for valid credentials and blocked every controlled invalid-credential event. Later experiments measured the modeled UDP exchange and observed reconnection after withholding. Independently labeled behavior and prospective ML admission across diverse conditions remain future work. [Final results and scope](../documentation/final-project-summary.md)

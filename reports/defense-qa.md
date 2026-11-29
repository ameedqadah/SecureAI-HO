# SecureAI-HO defense questions

**What did you implement in the simulator?**

An adapter between the 5G-LENA A3 algorithm and gNB RRC. The adapter evaluates the selected candidate before it dispatches the handover request.

**Where does the project differ from standardized 5G security?**

3GPP specifies security context and handover key handling. Our prototype adds a separate, experimental policy gate to the simulator's X2 path, with pre-provisioned credentials inside the process.

**What does the cryptographic exchange verify?**

The two modeled endpoints prove possession of the shared root through directional keys. AES-GCM verifies integrity, while the receiver checks timestamp, sequence and expected context. The response also binds to the request sequence.

**Why is the same RRC latency observed with and without the overlay?**

The exchange occurs before the RRC start trace and does not advance simulation time. We recorded 29.98 ± 1.85 µs of host verification time separately.

**Why do withheld runs receive all packets?**

The UE continued receiving UDP via its source cell during the nine-second window. A longer exploratory run demonstrated that a UE can later reconnect to the other cell.

**Does 152/152 imply a real-world detection rate?**

It is the disposition of known credential-invalid fixture events. The count includes repeated reports within the same runs. The experiment does not estimate field detection rates.

**Why did the supervised models underperform?**

Each matched credential case had the same first-report radio values. The trained classifiers performed like the class-prior baseline. Credential validity requires cryptographic evidence.

**What did the anomaly pilot establish?**

It verified the grouped training, calibration and held-out evaluation path on generated behavior windows. At the selected threshold, Isolation Forest flagged 26 of 64 held-out weak-target windows. Performance on ns-3 or real telemetry remains unmeasured.

**What happens when cryptography fails and the risk score is low?**

The request is rejected before RRC starts. An integrated regression test exercises this exact combination.

**What would make the next experiment stronger?**

Use multiple UEs and cells, test varied motion and link conditions, assign behavioral labels independently, and include actual exchange delay and reconnection. Then compare rules-only and ML-assisted policies across held-out scenario groups.

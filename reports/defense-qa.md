# SecureAI-HO defense questions

**What did you implement in the simulator?**

An adapter between the 5G-LENA A3 algorithm and gNB RRC. The adapter evaluates the selected candidate before it dispatches the handover request.

**Where does the project differ from standardized 5G security?**

3GPP specifies security context and handover key handling. Our prototype adds a separate, experimental policy gate to the simulator's X2 path, with pre-provisioned credentials inside the process.

**What does the cryptographic exchange verify?**

The two modeled endpoints prove possession of the shared root through directional keys. AES-GCM verifies integrity, while the receiver checks timestamp, sequence and expected context. The response also binds to the request sequence.

**Why is the same RRC latency observed with and without the overlay?**

In the synchronous campaign the exchange occurred before the RRC start trace at one simulation timestamp. We recorded 29.98 ± 1.85 µs of host verification time. The later asynchronous experiments also measured UDP exchange time. The verified Phase 14 case recorded 20.112 ms before admission and 3.42255 ms from RRC start to completion.

**Why do withheld runs receive all packets?**

The UE continued receiving UDP via its source cell during the nine-second window. A longer exploratory run demonstrated that a UE can later reconnect to the other cell.

**Does 152/152 imply a real-world detection rate?**

It is the disposition of known credential-invalid fixture events. The count includes repeated reports within the same runs. The experiment does not estimate field detection rates.

**Why did the supervised models underperform?**

Each matched credential case had the same first-report radio values. The trained classifiers performed like the class-prior baseline. Credential validity requires cryptographic evidence.

**What did the anomaly pilot establish?**

Isolation Forest flagged 26 of 64 held-out weak-target windows in the synthetic pilot. A separate ns-3 mobility study measured stop-and-go ROC-AUC of 0.898 using radio features and 0.953 with motion features. A velocity-change rule reached 1.000. All simulated profiles had valid credentials. Field performance and attack detection remain unmeasured. [Mobility validation](../documentation/mobility-validation.md)

**What happens when cryptography fails and the risk score is low?**

The request is rejected before RRC starts. An integrated regression test exercises this exact combination.

**What would make the next experiment stronger?**

The submitted project already measures simulated exchange delay and observes recovery connections. Future work could test independent credentials for both candidate cells, vary geometry and mobility across held-out groups, and obtain independent behavioral outcome labels. [Archived proposal](../documentation/future-work/phase15-plan.md)

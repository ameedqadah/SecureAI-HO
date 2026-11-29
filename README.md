# SecureAI-HO

SecureAI-HO is a university research prototype for security-aware handover in simulated 5G NR networks. It adds a credential check and policy gate to measurement-driven A3 handover. Its 60-run evaluation compares stock A3, the verified overlay and controlled withholding cases. ML evaluation and post-quantum benchmarking run offline.

## Report and reproduction

- [Research report and diagrams](reports/research-report.md)
- [Offline defense presentation](reports/defense.html)
- [Defense Q&A](reports/defense-qa.md)
- [Reproduction guide](documentation/reproduction.md)
- [Final campaign evidence](reports/evidence)

## Engineering milestones

- [Phase 0 feasibility and roadmap](documentation/phase-0.md)
- [Phase 1 environment and acceptance checks](documentation/environment.md)
- [Phase 2 NR baseline and run instructions](documentation/baseline.md)
- [Phase 3 measurement-driven handover](documentation/handover.md)
- [Phase 4 experimental handover authentication](documentation/security.md)
- [Phase 5 defensive fixtures](documentation/defense-fixtures.md)
- [Phase 6 simulation telemetry and dataset generation](documentation/dataset.md)
- [Phase 7 ML negative-control evaluation](documentation/ml-evaluation.md)
- [Phase 8 handover decision policy](documentation/decision-engine.md)
- [Phase 9 post-quantum microbenchmark](documentation/pqc.md)
- [Phase 10 experiment dashboard](documentation/dashboard.md)
- [Phase 11 matched simulator evaluation](documentation/evaluation.md)
- [Follow-up mobility validation on ns-3 measurements](documentation/mobility-validation.md)
- [Follow-up recovery after withheld transfers](documentation/recovery.md)
- [Follow-up security exchange over simulated UDP](documentation/security-transport.md)

The prototype covers the modeled A3/X2 handover path and includes a standalone UDP transport experiment. ML-assisted handover validation and integration of the networked exchange into the A3 gate remain future work.

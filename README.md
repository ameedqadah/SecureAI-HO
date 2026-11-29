# SecureAI-HO

SecureAI-HO is a university research project on security-aware handover in simulated 5G NR networks. The planned comparison covers a radio baseline, a rules-based security overlay, and an ML-assisted overlay with mandatory cryptographic checks.

- [Phase 0 feasibility and roadmap](documentation/phase-0.md)
- [Phase 1 environment and acceptance checks](documentation/environment.md)
- [Phase 2 NR baseline and run instructions](documentation/baseline.md)
- [Phase 3 measurement-driven handover](documentation/handover.md)
- [Phase 4 experimental handover authentication](documentation/security.md)
- [Phase 5 defensive fixtures](documentation/defense-fixtures.md)
- [Phase 6 simulation telemetry and dataset generation](documentation/dataset.md)

Phase 6 passed on Ubuntu 24.04 via WSL 2. The dataset generator joins measured radio reports to gate decisions and keeps matched RNG runs together in the same split.

# SecureAI-HO

SecureAI-HO is a university research project on security-aware handover in simulated 5G NR networks. The planned comparison covers a radio baseline, a rules-based security overlay, and an ML-assisted overlay with mandatory cryptographic checks.

- [Phase 0 feasibility and roadmap](documentation/phase-0.md)
- [Phase 1 environment and acceptance checks](documentation/environment.md)
- [Phase 2 NR baseline and run instructions](documentation/baseline.md)

Phase 2 passed on Ubuntu 24.04 via WSL 2. The project baseline establishes an NR connection, moves the UE at the configured speed, and delivers UDP traffic. Phase 3 adds measurement-driven handover and records its outcome.

# SecureAI-HO

SecureAI-HO is a university research project on security-aware handover in simulated 5G NR networks. The planned comparison covers a radio baseline, a rules-based security overlay, and an ML-assisted overlay with mandatory cryptographic checks.

- [Phase 0 feasibility and roadmap](documentation/phase-0.md)
- [Phase 1 environment and acceptance checks](documentation/environment.md)
- [Phase 2 NR baseline and run instructions](documentation/baseline.md)
- [Phase 3 measurement-driven handover](documentation/handover.md)

Phase 3 passed on Ubuntu 24.04 via WSL 2. The baseline completes measurement-driven A3 handover and receives UDP on the target cell. A matched run with a strict target admission threshold demonstrates the simulator's pre-trigger gate.

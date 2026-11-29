# Phase 5 defensive fixtures

The [fixture runner](../tests/handover-defense-fixtures.cc) exercises the local security verifier with synthetic inputs. The integrated ns-3 cases exercise the A3 gate and RRC outcome. Together they distinguish invalid credentials and contexts from authenticated behavior that needs an independent policy.

| Fixture | Expected verification behavior | Observed |
|---|---|---|
| Duplicate authenticated request | Reject the previously accepted sequence | 1 rejected |
| Unknown credential and different target binding | Reject when the verification key differs | 2 rejected |
| Invalid authentication tag | Reject on integrity failure | 1 rejected |
| Context mismatch | Reject even with a valid tag | 1 rejected |
| Expired request | Reject an authenticated timestamp outside the freshness window | 1 rejected |
| Normal, recovery and benign burst | Accept valid requests | 10 accepted |
| Authenticated burst labeled anomalous | Accept at the cryptographic layer | 8 accepted |

The two burst fixtures use the same message count and relative timing. The anomalous label is assigned by the fixture and supplies no evidence of behavioral detection. The burst tests make no claims about network saturation, resource exhaustion, or live cellular attacks.

In matching 9 s radio runs, stock A3 and the credentialed overlay each reached cell 2 and received 799 of 800 UDP packets. The overlay denied all five attempts in each missing-credential and invalid-key run, and both remained on cell 1. Stock A3 provides a radio control without the experimental verifier. The other invalid-envelope cases exercise the verifier directly.

## Reproduce in Ubuntu Bash

Build with the commands in the [Phase 4 security guide](security.md), then run:

```bash
cd "$HOME/secureai-ho-toolchain/security-build"
ctest --output-on-failure
./handover-defense-fixtures > defense-fixtures.csv
./secureai-ho-secure --handover=a3
```

Expect five passing CTest suites and 24 CSV event rows. Two executions produced identical CSV output. The CSV contains synthetic ground truth and expected and observed verdicts. Keep it as regression evidence. The later ML dataset will use simulation-run telemetry with separate labels and run-level grouping.

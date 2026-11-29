# Phase 8 handover decision policy

The [decision policy](../decision_engine/handover-policy.cc) runs after stock A3 selects a radio candidate and the overlay finishes mutual cryptographic verification. It returns one of three actions:

| Verification and score | Action |
|---|---|
| Verification failed or credentials unavailable | Reject for every score |
| Verification passed, no score or finite score from 0 up to 0.8 | Allow |
| Verification passed, score at least 0.8 or malformed | Hold for review |

Only Allow forwards the attempt to gNB RRC. Review withholds the attempt and records a separate disposition. The simulator has no review workflow and repeats evaluation on subsequent A3 reports. The policy logs the verification reason separately from its action.

The simulator defaults to no score. Its explicit `--riskFixture=low` and `--riskFixture=high` switches supply fixed scores of 0.1 and 0.9 for regression testing. The 0.8 threshold is an engineering test setting. The Phase 7 synthetic scorer has no validated ns-3 feature contract and remains offline. Alternative target selection and multifeature trust scores are outside this phase.

## Tests in Ubuntu Bash

Build with the [security guide](security.md), then run:

```bash
cd "$HOME/secureai-ho-toolchain/security-build"
ctest --output-on-failure
./secureai-ho-secure --handover=secure
./secureai-ho-secure --handover=secure --riskFixture=high
./secureai-ho-secure --handover=secure-invalid-key --riskFixture=low
```

| Matched radio case | Policy counts | Handover starts / completions | Final cell |
|---|---|---:|---:|
| Verified, no score | 1 allow | 1 / 1 | 2 |
| Verified, high fixture | 5 reviews | 0 / 0 | 1 |
| Invalid key, low fixture | 5 rejects | 0 / 0 | 1 |

Eight CTest suites passed. Policy unit checks cover the threshold boundary, absent scores, malformed scores, and the cryptographic veto. The matched 9 s cases test the gate; they provide neither model accuracy nor long-horizon service availability estimates.

The Phase 6 matrix reran successfully. Its measurement, outcome and run CSVs were byte-identical to the verified Phase 6 outputs.

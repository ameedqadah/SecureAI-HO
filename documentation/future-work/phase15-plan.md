# Future work proposal — two-candidate asynchronous handover (Phase 15)

Development ended at Phase 14. The experimental design below is retained for academic discussion. All proposed runs, measures and acceptance criteria below are hypothetical. The submitted results are in the [final project summary](../final-project-summary.md).

## Current checkpoint

Phase 14 validated a one-UE, three-gNB scenario on the pinned ns-3.49 and 5G-LENA revisions. At seed 1, 10 m/s and one overlapping-coverage geometry, all 15 source reports contained both eligible neighbours. In the verified case, A3 selected cell 2, the asynchronous exchange completed in 20.112 ms and one RRC handover completed. The invalid-key and delayed-confirmation cases completed no A3 handovers. Both later reconnected to cell 2 after radio link failure, outside the gate.

The implementation and evidence are recorded in commits `d235e7b` and `21e0bb6`. All 28 project tests, both upstream handover suites, the three Phase 14 runs, an independent repeat, and dashboard AppTest passed. The clean checkpoint before this plan is `21e0bb6`.

Phase 14 did not provision credentials for both candidates. Its physical traces selected cell 2, while candidate replacement and withdrawal were tested using deterministic A3 SAP fixtures. One seed, speed and geometry do not establish robustness. Recovery attachment remains outside the security gate. No online ML or candidate ranking has been validated.

## Objective

Extend the existing three-cell, one-UE experiment to determine whether **both candidate cells can be independently verified**, and whether a newer real A3 report can safely replace a candidate while its asynchronous exchange is pending. Keep the existing cryptographic veto, transaction binding, freshness and exclusive timeout behavior. This phase measures the policy behavior. It does not claim that radio behavior establishes malicious intent.

## Experimental matrix

Use matched configurations across policy arms. Hold traffic, radio settings, simulation duration, UE start position and candidate credentials fixed within each matched group. Assign distinct roots or credentials to the UE–cell-2 and UE–cell-3 relationships, and verify that each key is bound to its intended target.

| Factor | Planned values |
|---|---|
| RNG seed | At least 10 documented independent seeds, beginning at 1. Keep seeds grouped across every matched arm. |
| UE speed | 5, 10 and 20 m/s, with constant-velocity profiles and documented heading. |
| Geometry | The Phase 14 reference geometry; a balanced geometry with cells 2 and 3 at comparable path loss; and a geometry where the stronger candidate changes along the route. Preserve cell 1 as the serving cell during the measurement window. |
| Credential arm | Valid independent credentials for both candidates; invalid cell-2 credential with cell-3 valid; valid cell-2 credential with invalid cell-3 credential; and both invalid as a negative control. |
| Control-link delay | 0, 10, 49 and 50 ms one way to cover prompt exchange, near-deadline completion and a reply after the 100 ms deadline. |
| Candidate policy | Stock A3 nomination observed by the existing gate. The gate continues to verify the nominated target and does not silently substitute another target. |

Before launching the full matrix, run a pilot that verifies two eligible neighbours appear in actual A3 measurement reports for every selected geometry and that the preferred candidate changes in the switching geometry. Publish the finalized topology coordinates, direction, radio profile, seed list and run count in the experiment manifest. If a geometry fails either measurement check, document and correct that geometry before collecting its matrix results.

## Candidate replacement experiment

In the switching geometry, first record a real nomination for candidate A and begin its UDP verification. Arrange the path and reporting configuration so a later, eligible A3 report nominates candidate B before A's verification completes. Give each candidate its own valid credential relationship. Record the report time, candidate RSRP indices, transaction ID, request and confirmation times, target verdict and final gate disposition.

The replacement rule is explicit. A newer A3 nomination supersedes the older pending candidate. The old transaction is retired before candidate B starts verification. A delayed confirmation for A must be recognized as obsolete and cannot start RRC. Only a timely valid confirmation associated with the still-current candidate B may authorize one handover. If the simulator's A3 timing cannot naturally place a replacement inside the exchange window, record that result and retain a deterministic SAP event-order fixture. Do not present the fixture as a naturally observed radio event.

## Measures and recorded evidence

Record every run's seed, geometry, speed, UE position, serving cell, both neighbour measurements, selected candidate, credential target, transaction IDs, target verdicts, candidate replacements and withdrawals. Capture:

- Fraction of source reports containing two eligible neighbours and the strongest-candidate sequence over time.
- Candidate nominations, duplicate nominations, supersessions, withdrawals, obsolete confirmations and terminal decisions by transaction ID.
- Authentication acceptance and rejection by target, including target-binding and request-context failures.
- Simulated request-to-confirmation round-trip time and nomination-to-decision time, separately from host cryptographic processing time.
- A3 handover starts and completions by target, RRC latency, final serving cell, UDP delivery and packet loss.
- Radio-link failures, reconnection events and service gaps, counted separately from A3 handovers.
- Per-seed paired differences and aggregate mean, standard deviation and confidence intervals for network outcomes.

Preserve raw traces and a machine-readable manifest. Repeated runs must match on deterministic simulated fields for the same seed and configuration. Report host timing as environment-dependent.

## Regression tests

Keep the existing 28 project cases. Add tests for:

1. A valid confirmation for either independently provisioned target permits at most one RRC handover to that target.
2. A real newer candidate report supersedes a pending transaction, and the obsolete confirmation does not call RRC.
3. Duplicate nominations do not create a second transaction or extend its deadline.
4. A leave report withdraws the current candidate and blocks its later confirmation.
5. Invalid credentials for either target, wrong-target binding, mismatched transaction ID, stale confirmation and confirmation at or after the exclusive deadline cannot authorize a handover.
6. Timeout and confirmation at the exact deadline in both callback orders produce one rejection and zero RRC starts.
7. The replacement fixture yields one terminal disposition per transaction and at most one RRC start.
8. The physical scenario asserts that both eligible neighbours occur in the same native A3 report, selected candidates match the stock A3 strongest report entry, and transaction records join to source measurements and RRC outcomes.

Also run both upstream NR handover suites and re-run the Phase 14 reference plus the historical synchronous reproduction as regression checks.

## Acceptance criteria

Phase 15 is accepted when:

- The pinned build and all existing plus new tests pass from a clean checkout.
- Each planned geometry passes the pilot's two-neighbour report check, and the switching geometry records a real change in preferred A3 candidate.
- Both target credentials independently pass when configured correctly. Invalid credentials for either target never start RRC.
- In replacement tests, candidate A's late confirmation never starts RRC after candidate B supersedes it. At most one current candidate transaction can dispatch a handover, and its RRC target matches that transaction.
- Same-seed, same-configuration simulated results reproduce. Host cryptographic timing is reported separately.
- The collected matrix, manifest and dashboard view use recorded simulation evidence and distinguish A3 handovers from recovery connections.
- Documentation states the tested conditions, observed sample sizes, limitations and failure cases without extending the claims to attacks or operational detection.

If the switching geometry does not naturally produce replacement during pending verification, Phase 15 may report that negative result. The deterministic fixture still must validate the security invariant. Do not proceed to multi-UE concurrency or online ML target ranking until the physical report and transaction evidence satisfy the criteria above.

## Work boundary

This proposal and subsequent extensions are outside the final university submission's implementation scope.

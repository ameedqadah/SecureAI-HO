# Simulated transport for the security exchange

The [transport experiment](../simulation/secureai-ho-transport.cc) sends the existing protected request and response over two ns-3 UDP sockets on a 10 Mbps point-to-point link. It runs separately from the A3 scenario and uses the same HKDF/AES-GCM endpoint code. The wire envelope has a big-endian sequence and timestamp, an eight-byte ciphertext and a 16-byte tag. The receiver derives the IV from the sequence and verifies the response against that request's sequence.

The target checks the request's per-message freshness using the shared simulation clock at millisecond resolution. The UE also enforces a separate exchange deadline. A late confirmation does not change the timeout decision, and its arrival can still be recorded. This model excludes radio scheduling, loss, retransmissions, queue competition, clock skew and simulated cryptographic processing time.

## Observed results

| One-way link delay | UE deadline | Request arrival | Confirmation arrival | Target / UE outcome |
|---:|---:|---:|---:|---|
| 0 ms | 100 ms | 0.056 ms | 0.112 ms | Accepted / accepted |
| 10 ms | 100 ms | 10.056 ms | 20.112 ms | Accepted / accepted |
| 40 ms | 100 ms | 40.056 ms | 80.112 ms | Accepted / accepted |
| 49 ms | 100 ms | 49.056 ms | 98.112 ms | Accepted / accepted |
| 50 ms | 100 ms | 50.056 ms | 100.112 ms | Accepted / timeout |
| 60 ms | 100 ms | 60.056 ms | 120.112 ms | Accepted / timeout |
| 100 ms | 300 ms | 100.056 ms | 200.112 ms | Accepted / accepted |
| 101 ms | 300 ms | 101.056 ms | — | Expired / timeout |
| 110 ms | 300 ms | 110.056 ms | — | Expired / timeout |

Each UDP message carried 40 bytes of protected-envelope fields. The point-to-point `MacTx` trace counted 70 bytes per message with headers, for 140 bytes whenever the target sent a confirmation. The 100 ms one-way case was valid because the endpoint's age calculation uses whole milliseconds and allows an age of exactly 100 ms. The exchange deadline uses exact simulation time.

The experiment verifies a transport implementation and quantifies a modeled timing budget. End-to-end A3 integration would need asynchronous state at the candidate gate so the source can defer the RRC request and check that the candidate remains current when the confirmation arrives.

## Reproduce in Ubuntu Bash

Rebuild from the [security guide](security.md), then run:

```bash
cd "$HOME/secureai-ho-toolchain/security-build"
ctest --output-on-failure
./secureai-ho-transport --oneWayMs=10 --deadlineMs=100
./secureai-ho-transport --oneWayMs=50 --deadlineMs=100
./secureai-ho-transport --oneWayMs=110 --deadlineMs=300
```

Expect eleven passing CTest cases, including three transport cases. The example commands log a timely confirmation, a late confirmation and an expired request, respectively. Each prints one `transport` record. An arrival value of `-1` indicates that no message arrived in that direction.

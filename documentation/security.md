# Phase 4 experimental handover authentication

The simulation routes the stock A3 algorithm's `TriggerHandover` through a project-owned SAP adapter before calling gNB RRC. Each modeled UE–target pair receives a fresh random shared root per simulation. HKDF-SHA256 derives separate AES-256-GCM keys for the two directions, scoped to the protocol version, UE, source and target. Each direction has one sending endpoint and a monotonically increasing sequence encoded into a 96-bit GCM IV. Provision a fresh root before resetting counters or recreating an endpoint.

The UE sends a protected context containing its local RNTI. The target verifies the tag, the authenticated simulation timestamp, the sequence and the expected context. The target returns a protected confirmation containing the request sequence. The UE verifies that confirmation before the gate forwards the request. A valid authenticated message must be at most 100 ms old, and a receiver only advances its sequence state after all checks pass. GCM provides integrity for both messages and HKDF uses HMAC-SHA256 internally.

The provisioning authority and both endpoints run inside one simulation process. Messages are exchanged as in-memory objects at one simulation timestamp. The RRC latency therefore excludes communication or processing delay for the experimental exchange. This is a pre-trigger overlay on the simulated A3 path. Initial attachment, reconnection, credential compromise, and standardized 3GPP security procedures are outside this overlay's scope.

[OpenSSL HKDF](https://docs.openssl.org/3.0/man3/EVP_PKEY_CTX_set_hkdf_md/) · [OpenSSL EVP encryption](https://docs.openssl.org/3.0/man3/EVP_EncryptInit/) · [NIST AES-GCM](https://csrc.nist.gov/pubs/sp/800/38/d/final)

## Build and test in Ubuntu Bash

Use the [Phase 1 build](environment.md) and Ubuntu package `libssl-dev` (observed revision `3.0.13-0ubuntu3.16`). From the project root:

```bash
CXX=g++-13 cmake -S security -B "$HOME/secureai-ho-toolchain/security-build" \
  -G Ninja -DNS3_BUILD="$HOME/secureai-ho-toolchain/ns-3.49/build"
cmake --build "$HOME/secureai-ho-toolchain/security-build" -j 4
ctest --test-dir "$HOME/secureai-ho-toolchain/security-build" -V
```

Expect one verification suite with ten cases and three integration tests. The simulation exits unsuccessfully if observed decisions or serving-cell state contradict the chosen mode.

| Case | Gate decisions | Handover starts / completions | Final cell | UDP RX / TX |
|---|---|---:|---:|---:|
| Shared root | One allow | 1 / 1 | 2 | 799 / 800 |
| Missing credential | Five denials | 0 / 0 | 1 | 800 / 800 |
| Non-matching root | Five denials | 0 / 0 | 1 | 800 / 800 |

The accepted run received 436 UDP packets after handover. These observations cover the 9 s paired smoke tests. The verification suite covers invalid tags, wrong keys and target binding, wrong context, future and expired timestamps, duplicate sequences and request-bound confirmation.

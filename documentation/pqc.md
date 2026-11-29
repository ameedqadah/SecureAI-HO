# Phase 9 post-quantum microbenchmark

The [benchmark](../pqc/benchmark.py) compares three HPKE suites on a 64-byte payload with HKDF-SHA256 and AES-256-GCM. It uses library-provided X25519, ML-KEM-768 and X-Wing (ML-KEM-768 plus X25519). A separate benchmark measures raw ML-KEM encapsulation and decapsulation. The signature benchmark compares Ed25519 and ML-DSA-65 on the same payload. All operations run locally in Windows Python 3.11.9, using cryptography 50.0.2 with its OpenSSL 4.0.3 backend.

Each operation warms up for 10 calls and then runs seven batches of 500 calls. The report records wall time and process CPU time as per-call means, with sample standard deviations across the batch means. The HPKE measurements reuse a recipient key and cover encryption and decryption together. Recipient key generation is timed separately. Reported sizes are raw encapsulation or envelope sizes, without certificates or network headers. A separate tracemalloc pass captures Python-managed allocation peaks. Native OpenSSL memory and total process RSS are outside that measurement.

## Observed results

| HPKE suite | Encapsulation bytes | Envelope bytes | Key generation mean (µs) | Encrypt + decrypt mean ± SD (µs) |
|---|---:|---:|---:|---:|
| X25519 | 32 | 112 | 25.1 | 108.5 ± 2.6 |
| ML-KEM-768 | 1,088 | 1,168 | 115.8 | 96.2 ± 1.2 |
| X-Wing | 1,120 | 1,200 | 146.1 | 182.3 ± 1.2 |

Raw ML-KEM-768 encapsulation and decapsulation together averaged 75.3 µs. They produced a 32-byte shared secret and a 1,088-byte encapsulation. Ed25519 signatures occupied 64 bytes and averaged 25.2 µs to sign and 72.2 µs to verify. ML-DSA-65 signatures occupied 3,309 bytes and averaged 643.4 µs to sign and 121.5 µs to verify. These results describe the recorded host and library build.

Two full benchmark executions passed HPKE round trips, context mismatch rejection, ML-KEM shared-secret agreement and signature checks. Observed encoded sizes also matched across runs.

## Reproduce in Windows PowerShell

From the workspace root:

```powershell
py -3.11 -m venv pqc/.venv
.\pqc\.venv\Scripts\python.exe -m pip install --only-binary=:all: -r pqc/requirements-win-py311.txt
.\pqc\.venv\Scripts\python.exe -m pip check
.\pqc\.venv\Scripts\python.exe pqc/benchmark.py --output results/runs/phase9-pqc.json
```

Use a fresh output filename. The benchmark records measurements and runtime metadata in JSON.

## Extension scope

The PQC benchmark runs independently of the experimental A3 overlay. Its timings exclude cellular signaling and do not estimate handover latency. Secure alternative target selection remains future work. The current SAP adapter receives the single target chosen by A3, so a candidate-ranking experiment would need a multi-candidate interface and a third viable cell. Predictive handover, CHO and O-RAN integration remain proposed extensions.

[cryptography HPKE API](https://cryptography.io/en/50.0.2/hazmat/primitives/hpke/) · [NIST ML-KEM](https://csrc.nist.gov/pubs/fips/203/final) · [NIST ML-DSA](https://csrc.nist.gov/pubs/fips/204/final)

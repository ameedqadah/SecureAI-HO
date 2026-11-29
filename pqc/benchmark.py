"""Measure library-provided HPKE and signature operations in a local process."""

import argparse
import json
from pathlib import Path
import platform
import statistics
import time
import tracemalloc

import cryptography
from cryptography.exceptions import InvalidSignature, InvalidTag
from cryptography.hazmat.backends.openssl.backend import backend
from cryptography.hazmat.primitives.asymmetric import ed25519, mldsa, mlkem, x25519
from cryptography.hazmat.primitives.hpke import AEAD, KDF, KEM, MLKEM768X25519PrivateKey, Suite


PAYLOAD = bytes(range(64))
CONTEXT = b"SecureAI-HO Phase 9 benchmark v1"


def measure(operation, rounds, iterations):
    for _ in range(10):
        operation()
    wall, cpu = [], []
    for _ in range(rounds):
        started = time.perf_counter_ns()
        cpu_started = time.process_time_ns()
        for _ in range(iterations):
            operation()
        cpu.append((time.process_time_ns() - cpu_started) / iterations / 1000)
        wall.append((time.perf_counter_ns() - started) / iterations / 1000)
    tracemalloc.start()
    try:
        operation()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return {
        "wall_mean_us": statistics.mean(wall),
        "wall_sample_sd_us": statistics.stdev(wall),
        "cpu_mean_us": statistics.mean(cpu),
        "cpu_sample_sd_us": statistics.stdev(cpu),
        "wall_batch_us_per_operation": wall,
        "cpu_batch_us_per_operation": cpu,
        "python_allocation_peak_bytes": peak,
    }


def generate_hybrid_key():
    return MLKEM768X25519PrivateKey(
        mlkem.MLKEM768PrivateKey.generate(), x25519.X25519PrivateKey.generate()
    )


def mlkem_benchmark(rounds, iterations):
    private_key = mlkem.MLKEM768PrivateKey.generate()
    public_key = private_key.public_key()
    sample_secret, sample_ciphertext = public_key.encapsulate()

    def roundtrip():
        secret, ciphertext = public_key.encapsulate()
        if private_key.decapsulate(ciphertext) != secret:
            raise RuntimeError("ML-KEM endpoints derived different secrets")

    return {
        "public_key_bytes": len(public_key.public_bytes_raw()),
        "ciphertext_bytes": len(sample_ciphertext),
        "shared_secret_bytes": len(sample_secret),
        "encapsulate_decapsulate": measure(roundtrip, rounds, iterations),
    }


def hpke_benchmark(kem, keygen, rounds, iterations):
    suite = Suite(kem, KDF.HKDF_SHA256, AEAD.AES_256_GCM)
    private_key = keygen()
    public_key = private_key.public_key()
    sample = suite.encrypt(PAYLOAD, public_key, CONTEXT)

    def roundtrip():
        ciphertext = suite.encrypt(PAYLOAD, public_key, CONTEXT)
        if suite.decrypt(ciphertext, private_key, CONTEXT) != PAYLOAD:
            raise RuntimeError("HPKE round trip returned the wrong payload")

    try:
        suite.decrypt(sample, private_key, CONTEXT + b"-mismatch")
    except InvalidTag:
        pass
    else:
        raise RuntimeError("HPKE accepted the wrong context")
    enc_bytes = kem.enc_length()
    if len(sample) != enc_bytes + len(PAYLOAD) + 16:
        raise RuntimeError("Unexpected HPKE envelope length")
    return {
        "encapsulated_key_bytes": enc_bytes,
        "envelope_bytes": len(sample),
        "recipient_keygen": measure(keygen, rounds, iterations),
        "encrypt_decrypt": measure(roundtrip, rounds, iterations),
    }


def signature_benchmark(keygen, rounds, iterations):
    private_key = keygen()
    public_key = private_key.public_key()
    signature = private_key.sign(PAYLOAD)
    public_key.verify(signature, PAYLOAD)
    try:
        public_key.verify(signature, PAYLOAD + b"!")
    except InvalidSignature:
        pass
    else:
        raise RuntimeError("Signature accepted the wrong payload")
    return {
        "public_key_bytes": len(public_key.public_bytes_raw()),
        "signature_bytes": len(signature),
        "keygen": measure(keygen, rounds, iterations),
        "sign": measure(lambda: private_key.sign(PAYLOAD), rounds, iterations),
        "verify": measure(lambda: public_key.verify(signature, PAYLOAD), rounds, iterations),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--rounds", type=int, default=7)
    parser.add_argument("--iterations", type=int, default=500)
    args = parser.parse_args()
    if args.rounds < 2 or args.iterations < 1 or args.output.exists():
        parser.error("provide at least two rounds, positive iterations, and a fresh output path")
    rounds, iterations = args.rounds, args.iterations
    suites = (
        ("x25519", KEM.X25519, x25519.X25519PrivateKey.generate),
        ("mlkem768", KEM.MLKEM768, mlkem.MLKEM768PrivateKey.generate),
        ("x_wing", KEM.MLKEM768_X25519, generate_hybrid_key),
    )
    report = {
        "schema_version": 1,
        "platform": platform.platform(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
        "cryptography": cryptography.__version__,
        "openssl": backend.openssl_version_text(),
        "payload_bytes": len(PAYLOAD),
        "rounds": rounds,
        "iterations_per_round": iterations,
        "hpke": {
            name: hpke_benchmark(kem, keygen, rounds, iterations)
            for name, kem, keygen in suites
        },
        "mlkem_primitive": mlkem_benchmark(rounds, iterations),
        "signatures": {
            name: signature_benchmark(keygen, rounds, iterations)
            for name, keygen in (
                ("ed25519", ed25519.Ed25519PrivateKey.generate),
                ("mldsa65", mldsa.MLDSA65PrivateKey.generate),
            )
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(report, stream, indent=2, allow_nan=False)
        stream.write("\n")
    print(f"Verified HPKE round trips and signature checks. Wrote {args.output}")


if __name__ == "__main__":
    main()

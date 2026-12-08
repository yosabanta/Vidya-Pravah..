"""AES-256-GCM biometric/token encryption, embedding distance, and EAR blink validation."""

from __future__ import annotations

import base64
import json
import math
import os
from typing import Any

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from app.config import get_settings
from app.core.exceptions import AppError

EMBEDDING_DIM = 128


def validate_embedding_vector(vector: list[float]) -> list[float]:
    """Validate that a face embedding is a finite non-zero 128-dimensional float list."""
    if not isinstance(vector, list) or len(vector) != EMBEDDING_DIM:
        raise ValueError(f"Face embedding must contain exactly {EMBEDDING_DIM} numbers.")

    cleaned: list[float] = []
    sq_norm = 0.0
    for val in vector:
        try:
            f = float(val)
        except (TypeError, ValueError) as exc:
            raise ValueError("Face embedding contains non-numeric values.") from exc
        if not math.isfinite(f) or abs(f) > 10.0:
            raise ValueError("Face embedding contains invalid or out-of-range values.")
        cleaned.append(f)
        sq_norm += f * f

    if math.sqrt(sq_norm) < 0.05:
        raise ValueError("Face embedding norm is too small (empty or invalid vector).")
    return cleaned


def euclidean_distance(a: list[float], b: list[float]) -> float:
    """Compute Euclidean (L2) distance between two 128-d face embeddings."""
    if len(a) != len(b):
        raise ValueError("Embedding dimensions do not match.")
    return math.sqrt(sum((x - y) ** 2 for x, y in zip(a, b)))


def cosine_similarity(a: list[float], b: list[float]) -> float:
    """Compute cosine similarity in [-1, 1] between two embeddings."""
    if len(a) != len(b):
        raise ValueError("Embedding dimensions do not match.")
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(y * y for y in b))
    if norm_a == 0.0 or norm_b == 0.0:
        return 0.0
    return dot / (norm_a * norm_b)


def compute_enrollment_centroid(
    samples: list[list[float]], max_intra_distance: float = 0.65
) -> list[float]:
    """Validate 3-5 multi-condition samples belong to one face and return averaged 128-d template."""
    if len(samples) < 3 or len(samples) > 10:
        raise ValueError("Enrollment requires between 3 and 10 captured face samples.")

    validated = [validate_embedding_vector(s) for s in samples]
    anchor = validated[0]
    for idx, sample in enumerate(validated[1:], start=2):
        dist = euclidean_distance(anchor, sample)
        if dist > max_intra_distance:
            raise ValueError(
                f"Sample {idx} diverges too far from sample 1 (distance {dist:.3f}). "
                "Ensure only one person is visible in consistent framing."
            )

    n = len(validated)
    return [sum(sample[i] for sample in validated) / n for i in range(EMBEDDING_DIM)]


def encrypt_bytes(plaintext: bytes, aad: str) -> dict[str, Any]:
    """Encrypt sensitive bytes using AES-256-GCM bound to Associated Authenticated Data (aad)."""
    key = get_settings().resolve_biometric_key_bytes()
    nonce = os.urandom(12)
    aesgcm = AESGCM(key)
    ciphertext = aesgcm.encrypt(nonce, plaintext, aad.encode("utf-8"))
    return {
        "alg": "AES-256-GCM",
        "nonce_b64": base64.b64encode(nonce).decode("ascii"),
        "ciphertext_b64": base64.b64encode(ciphertext).decode("ascii"),
    }


def decrypt_bytes(blob: dict[str, Any], aad: str) -> bytes:
    """Decrypt AES-256-GCM payload bound to the expected aad context."""
    if not isinstance(blob, dict) or blob.get("alg") != "AES-256-GCM":
        raise AppError("Corrupted encrypted payload metadata.", status_code=500)
    try:
        key = get_settings().resolve_biometric_key_bytes()
        nonce = base64.b64decode(blob["nonce_b64"])
        ciphertext = base64.b64decode(blob["ciphertext_b64"])
        aesgcm = AESGCM(key)
        return aesgcm.decrypt(nonce, ciphertext, aad.encode("utf-8"))
    except (InvalidTag, KeyError, ValueError) as exc:
        raise AppError(
            "Unable to decrypt protected record with active encryption key.",
            status_code=500,
            code="DECRYPTION_FAILED",
        ) from exc


def encrypt_embedding(vector: list[float], student_id: str) -> dict[str, Any]:
    """Serialize and AES-256-GCM encrypt a 128-d face embedding bound to student_id."""
    cleaned = validate_embedding_vector(vector)
    raw = json.dumps(cleaned, separators=(",", ":")).encode("utf-8")
    blob = encrypt_bytes(raw, aad=f"biometric:{student_id}")
    blob["dimension"] = EMBEDDING_DIM
    return blob


def decrypt_embedding(blob: dict[str, Any], student_id: str) -> list[float]:
    """Decrypt a student's AES-256-GCM face embedding bound strictly to student_id."""
    raw = decrypt_bytes(blob, aad=f"biometric:{student_id}")
    data = json.loads(raw.decode("utf-8"))
    return validate_embedding_vector(data)


def encrypt_token_for_display(raw_token: str, context_id: str) -> dict[str, Any]:
    """AES-256-GCM encrypt an opaque QR token so raw tokens are never stored plaintext in MongoDB."""
    return encrypt_bytes(raw_token.encode("utf-8"), aad=f"qr:{context_id}")


def decrypt_token_for_display(blob: dict[str, Any], context_id: str) -> str:
    """Decrypt an AES-256-GCM QR token for authorized display rendering."""
    return decrypt_bytes(blob, aad=f"qr:{context_id}").decode("utf-8")


def evaluate_blink_ear_sequence(
    ear_samples: list[float], ear_threshold: float = 0.23
) -> tuple[bool, str]:
    """Verify open -> blink (EAR <= threshold) -> reopen sequence from 68-landmark EAR telemetry."""
    if not isinstance(ear_samples, list) or len(ear_samples) < 3 or len(ear_samples) > 120:
        return False, "Blink challenge requires at least 3 valid Eye Aspect Ratio samples."

    vals: list[float] = []
    for v in ear_samples:
        try:
            f = float(v)
        except (TypeError, ValueError):
            return False, "Invalid EAR sample value."
        if not math.isfinite(f) or f <= 0.01 or f >= 0.85:
            return False, "Out-of-range EAR telemetry sample."
        vals.append(f)

    if max(vals) - min(vals) < 0.045:
        return False, "Insufficient eye movement variation detected for blink verification."

    # State machine: 0 = waiting open, 1 = saw open (waiting closed), 2 = saw closed (waiting reopen)
    state = 0
    for ear in vals:
        if state == 0 and ear > ear_threshold:
            state = 1
        elif state == 1 and ear <= ear_threshold:
            state = 2
        elif state == 2 and ear > ear_threshold:
            return True, "Blink cycle (open -> closed -> open) detected."

    return False, "Incomplete blink sequence: ensure eyes open, blink once, and reopen."

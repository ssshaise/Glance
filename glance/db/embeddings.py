"""Local Vector Embeddings engine for Glance Semantic History.

Provides 384-dimensional dense vectors with sentence-transformers
and an instant deterministic projection fallback for offline/air-gapped use.
"""

from __future__ import annotations

import math
import struct
import hashlib
from typing import List, Optional

EMBEDDING_DIM = 384
_model = None
_model_failed = False


def serialize_f32(vec: List[float]) -> bytes:
    """Serializes a float array into binary bytes format expected by sqlite-vec."""
    return struct.pack(f"{len(vec)}f", *vec)


def _fallback_embedding(text: str) -> List[float]:
    """Generates a normalized 384-dim deterministic projection vector for text."""
    vec = [0.0] * EMBEDDING_DIM
    words = text.lower().split()
    if not words:
        return vec

    for word in words:
        # Hash each token into 3 distinct dimensions with signed contributions
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        for i in range(3):
            dim = (h >> (i * 10)) % EMBEDDING_DIM
            sign = 1.0 if ((h >> (i * 10 + 9)) & 1) else -1.0
            vec[dim] += sign

    # L2 normalize
    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


def get_embedding(text: str) -> List[float]:
    """Computes a 384-dim dense vector embedding for text."""
    global _model, _model_failed

    clean_text = text.strip()
    if not clean_text:
        return [0.0] * EMBEDDING_DIM

    # Try sentence-transformers if available
    if not _model_failed:
        try:
            if _model is None:
                from sentence_transformers import SentenceTransformer
                # Use local cache if present, avoid blocking download
                _model = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
            emb = _model.encode(clean_text[:512], convert_to_numpy=True)
            return emb.tolist()
        except Exception as e:
            _model_failed = True

    return _fallback_embedding(clean_text)

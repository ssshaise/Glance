"""Local Vector Embeddings engine for Glance Semantic History using ONNX FastEmbed.

Provides 384-dimensional dense vectors using BAAI/bge-small-en-v1.5 via FastEmbed
(ONNX Runtime), eliminating heavy PyTorch/Torchvision binaries, with an instant
deterministic projection fallback for offline/air-gapped use.
"""

from __future__ import annotations

import os
import math
import struct
import hashlib
from pathlib import Path
from typing import List, Optional

EMBEDDING_DIM = 384
_embedding_model = None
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
        h = int(hashlib.md5(word.encode("utf-8")).hexdigest(), 16)
        for i in range(3):
            dim = (h >> (i * 10)) % EMBEDDING_DIM
            sign = 1.0 if ((h >> (i * 10 + 9)) & 1) else -1.0
            vec[dim] += sign

    norm = math.sqrt(sum(x * x for x in vec))
    if norm > 0:
        vec = [x / norm for x in vec]
    return vec


def get_embedding_model():
    """Initializes and caches FastEmbed ONNX model in %LOCALAPPDATA%\\Glance\\models."""
    global _embedding_model
    if _embedding_model is None:
        from config import CONFIG_DIR
        cache_dir = str(CONFIG_DIR / "models")
        from fastembed import TextEmbedding
        _embedding_model = TextEmbedding(
            model_name="BAAI/bge-small-en-v1.5",
            cache_dir=cache_dir
        )
    return _embedding_model


def get_embedding(text: str) -> List[float]:
    """Computes a 384-dim dense vector embedding for text using FastEmbed ONNX."""
    global _embedding_model, _model_failed

    clean_text = text.strip()
    if not clean_text:
        return [0.0] * EMBEDDING_DIM

    if not _model_failed:
        try:
            model = get_embedding_model()
            embeddings = list(model.embed([clean_text]))
            if embeddings and len(embeddings) > 0:
                vec = embeddings[0].tolist()
                return [float(x) for x in vec[:EMBEDDING_DIM]]
        except Exception:
            _model_failed = True

    return _fallback_embedding(clean_text)

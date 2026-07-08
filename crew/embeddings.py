"""crew/embeddings.py — the embedding seam.

Canon docs, content items, and learned memories all need vectors written to the
pgvector columns. Embeddings are produced through a small provider interface so
the model is a config choice, consistent with the LiteLLM gateway seam: in
production you point EMBEDDINGS_BASE_URL at the gateway and name a model; the
gateway routes to Voyage / OpenAI / a self-hosted embedder without code changes.

Two providers ship here:

  • GatewayEmbedder — POSTs to an OpenAI-compatible /v1/embeddings endpoint
    (LiteLLM exposes one). Requires `requests` and network. Used in real envs.

  • OfflineEmbedder — deterministic hash-based pseudo-vectors. NO semantic
    meaning; it exists so `seed.py`, migrations, and CI can run end-to-end with
    no network and still populate the vector columns and exercise hnsw indexes.
    Never use it for production retrieval.

Select with EMBEDDINGS_PROVIDER=gateway|offline (default: offline, so nothing
silently makes network calls). Keep EMBEDDINGS_DIM in sync with vector(N) in
the schema.
"""
from __future__ import annotations

import hashlib
import math
import os
import struct
from typing import Protocol


def embeddings_dim() -> int:
    return int(os.environ.get("EMBEDDINGS_DIM", "1024"))


class Embedder(Protocol):
    dim: int

    def embed(self, texts: list[str]) -> list[list[float]]:
        ...


class OfflineEmbedder:
    """Deterministic, network-free pseudo-embeddings for dev/CI only.

    Each text is expanded by hashing (text || counter) into a stream of floats
    in [-1, 1], then L2-normalised so cosine distance behaves. Identical text
    always yields an identical vector, which is enough to prove the storage and
    retrieval plumbing works — it is not a real semantic space.
    """

    def __init__(self, dim: int | None = None):
        self.dim = dim or embeddings_dim()

    def _one(self, text: str) -> list[float]:
        out: list[float] = []
        counter = 0
        while len(out) < self.dim:
            h = hashlib.sha256(f"{text}::{counter}".encode()).digest()
            # 8 floats per 32-byte digest (4 bytes each)
            for i in range(0, 32, 4):
                (u,) = struct.unpack(">I", h[i : i + 4])
                out.append((u / 0xFFFFFFFF) * 2.0 - 1.0)
            counter += 1
        out = out[: self.dim]
        norm = math.sqrt(sum(x * x for x in out)) or 1.0
        return [x / norm for x in out]

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]


class GatewayEmbedder:
    """Production embedder: OpenAI-compatible /v1/embeddings via the gateway."""

    def __init__(self, dim: int | None = None):
        self.dim = dim or embeddings_dim()
        self.base_url = os.environ.get("EMBEDDINGS_BASE_URL", "http://localhost:4000")
        self.model = os.environ.get("EMBEDDINGS_MODEL", "voyage-3")
        self.api_key = os.environ.get("EMBEDDINGS_API_KEY", "sk-noauth")

    def embed(self, texts: list[str]) -> list[list[float]]:
        import requests  # local import; only needed in this path

        resp = requests.post(
            f"{self.base_url.rstrip('/')}/v1/embeddings",
            headers={"Authorization": f"Bearer {self.api_key}"},
            json={"model": self.model, "input": texts},
            timeout=30,
        )
        resp.raise_for_status()
        data = resp.json()["data"]
        vecs = [row["embedding"] for row in sorted(data, key=lambda r: r["index"])]
        for v in vecs:
            if len(v) != self.dim:
                raise ValueError(
                    f"embedder returned dim {len(v)}, schema expects {self.dim}; "
                    f"set EMBEDDINGS_DIM and vector(N) to match"
                )
        return vecs


def get_embedder() -> Embedder:
    provider = os.environ.get("EMBEDDINGS_PROVIDER", "offline").lower()
    if provider == "gateway":
        return GatewayEmbedder()
    if provider == "offline":
        return OfflineEmbedder()
    raise ValueError(f"unknown EMBEDDINGS_PROVIDER={provider!r} (use gateway|offline)")


def to_pgvector(vec: list[float]) -> str:
    """Render a float list as a pgvector literal: '[0.1,0.2,...]'."""
    return "[" + ",".join(f"{x:.6f}" for x in vec) + "]"

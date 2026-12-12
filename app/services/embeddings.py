"""Bi-encoder embeddings (bge-small, 384-dim) with two interchangeable backends:
ONNX Runtime via fastembed (default, light) or sentence-transformers on PyTorch."""
from functools import lru_cache

import numpy as np

from ..config import get_settings


def _normalize(vectors: np.ndarray) -> np.ndarray:
    vectors = np.asarray(vectors, dtype=np.float32)
    norms = np.linalg.norm(vectors, axis=-1, keepdims=True)
    return vectors / np.clip(norms, 1e-12, None)


@lru_cache(maxsize=1)
def _model():
    s = get_settings()
    if s.inference_backend == "torch":
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(s.embed_model)

    from fastembed import TextEmbedding

    return TextEmbedding(s.embed_model, cache_dir=s.model_cache_dir, threads=s.inference_threads)


def embed_documents(texts: list[str], batch_size: int = 32) -> np.ndarray:
    if not texts:
        return np.zeros((0, get_settings().embed_dim), dtype=np.float32)
    model = _model()
    if get_settings().inference_backend == "torch":
        return model.encode(texts, batch_size=batch_size, normalize_embeddings=True, show_progress_bar=False)
    return _normalize(np.stack(list(model.embed(texts, batch_size=batch_size))))


@lru_cache(maxsize=None)
def _cached_query_embedder():
    """Built once so the cache size comes from settings."""

    @lru_cache(maxsize=get_settings().query_cache_size)
    def embed(query: str) -> tuple[float, ...]:
        text = get_settings().query_prefix + query
        model = _model()
        if get_settings().inference_backend == "torch":
            vec = model.encode(text, normalize_embeddings=True)
        else:
            vec = _normalize(next(iter(model.embed([text]))))
        return tuple(float(x) for x in vec)

    return embed


def embed_query(query: str) -> np.ndarray:
    # Tuples are hashable, so identical queries (UI examples, retries) skip the model entirely.
    return np.asarray(_cached_query_embedder()(query.strip()), dtype=np.float32)

"""Cross-encoder reranking (ms-marco MiniLM-L6), ONNX Runtime by default, PyTorch optional."""
from functools import lru_cache

from ..config import get_settings


def onnx_model_name(name: str) -> str:
    # The same MiniLM cross-encoder weights, exported to ONNX, are published under Xenova/.
    return name.replace("cross-encoder/", "Xenova/", 1) if name.startswith("cross-encoder/") else name


@lru_cache(maxsize=1)
def _model():
    s = get_settings()
    if s.inference_backend == "torch":
        from sentence_transformers import CrossEncoder

        return CrossEncoder(s.rerank_model)

    from fastembed.rerank.cross_encoder import TextCrossEncoder

    return TextCrossEncoder(
        onnx_model_name(s.rerank_model), cache_dir=s.model_cache_dir, threads=s.inference_threads
    )


def score_pairs(query: str, passages: list[str]) -> list[float]:
    if not passages:
        return []
    model = _model()
    if get_settings().inference_backend == "torch":
        return [float(x) for x in model.predict([(query, p) for p in passages])]
    return [float(x) for x in model.rerank(query, passages, batch_size=16)]


def warmup() -> None:
    """Load both models once (download on first run) so the first real request is fast."""
    from . import embeddings

    embeddings.embed_query("warm up")
    score_pairs("warm up", ["warm up passage"])

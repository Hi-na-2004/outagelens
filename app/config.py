from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql://outage:outage_dev@localhost:5432/outagelens"

    embed_model: str = "BAAI/bge-small-en-v1.5"
    embed_dim: int = 384
    query_prefix: str = "Represent this sentence for searching relevant passages: "
    rerank_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"

    # onnx: ONNX Runtime via fastembed (no PyTorch, ~4x less RAM, fits a 512 MB free server;
    #       uses a GPU automatically when onnxruntime-gpu and CUDA are available).
    # torch: sentence-transformers on PyTorch (the original setup).
    inference_backend: str = "onnx"
    model_cache_dir: str | None = None   # where ONNX models are downloaded (None = fastembed default)
    inference_threads: int | None = None  # ONNX intra-op threads (None = all cores)
    rerank_top: int = 0       # chunks sent to the cross-encoder after fusion (0 = same as candidates)
    query_cache_size: int = 512  # LRU cache of query embeddings (repeated queries skip the model)
    warmup: bool = True       # load models at startup so the first request is not slow

    chunk_words: int = 220
    chunk_overlap: int = 40
    candidates: int = 40      # chunks pulled from each retriever before fusion
    rrf_k: int = 60           # reciprocal-rank-fusion constant

    llm_provider: str = "none"  # none | ollama | anthropic
    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-sonnet-5-5"
    llm_timeout_s: float = 120.0


@lru_cache
def get_settings() -> Settings:
    return Settings()

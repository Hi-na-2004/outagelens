"""Download and load the embedding and reranking models once (used at build time on Render,
so a sleeping free server does not re-download them on every wake-up)."""
import time

from app.config import get_settings
from app.services import rerank

if __name__ == "__main__":
    t0 = time.perf_counter()
    rerank.warmup()
    s = get_settings()
    print(f"models ready ({s.inference_backend}, cache={s.model_cache_dir}) in {time.perf_counter() - t0:.1f}s")

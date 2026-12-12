"""Latency of the two inference backends on the same machine and the same index.

For each backend (torch = sentence-transformers on PyTorch, onnx = ONNX Runtime via fastembed)
it runs every evaluation query through hybrid search with and without reranking, with the
query-embedding cache turned off, and reports per-stage p50/p95 from the API's own timings.
Writes results/backends.md.

    python -m scripts.compare_backends --queries eval/queries.final2.jsonl
    python -m scripts.compare_backends --backends onnx --rerank-top 40 20
"""
import argparse
import json
import resource
from pathlib import Path

from app.config import get_settings
from app.metrics import percentile
from app.services import embeddings, rerank, retrieval


def use_backend(name: str, rerank_top: int) -> None:
    s = get_settings()
    s.inference_backend = name
    s.rerank_top = rerank_top
    s.query_cache_size = 0  # every query really runs the model
    embeddings._model.cache_clear()
    embeddings._cached_query_embedder.cache_clear()
    rerank._model.cache_clear()


def stage(results: list[dict], key: str) -> str:
    vals = [r[key] for r in results if key in r]
    return f"{percentile(vals, 50):.0f} / {percentile(vals, 95):.0f}" if vals else "-"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--queries", default="eval/queries.final2.jsonl")
    ap.add_argument("--backends", nargs="+", default=["torch", "onnx"])
    ap.add_argument("--rerank-top", type=int, nargs="+", default=[0], help="0 = all candidates")
    ap.add_argument("--out", default="results/backends.md")
    a = ap.parse_args()

    queries = [json.loads(l)["query"] for l in Path(a.queries).open() if l.strip()]
    lines = [
        f"{len(queries)} queries per row, query cache off. Cells are p50 / p95 in ms.\n",
        "| Backend | Rerank top | Embed | Rerank | Total (hybrid) | Total (hybrid + rerank) |",
        "|---|---|---|---|---|---|",
    ]
    for backend in a.backends:
        for top in a.rerank_top:
            use_backend(backend, top)
            retrieval.search(queries[0], rerank=True)  # load models, not timed
            plain = [retrieval.search(q, mode="hybrid")["timings_ms"] for q in queries]
            reranked = [retrieval.search(q, mode="hybrid", rerank=True)["timings_ms"] for q in queries]
            row = (f"| {backend} | {top or get_settings().candidates} | {stage(plain, 'embed_ms')} | "
                   f"{stage(reranked, 'rerank_ms')} | {stage(plain, 'total_ms')} | {stage(reranked, 'total_ms')} |")
            lines.append(row)
            print(row, flush=True)

    peak_mb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024
    lines.append(f"\nPeak memory of this process (all backends loaded over the run): {peak_mb:.0f} MB.")
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()

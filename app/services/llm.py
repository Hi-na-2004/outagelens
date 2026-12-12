import httpx

from ..config import get_settings


class LLMUnavailable(RuntimeError):
    pass


def generate(prompt: str, system: str = "", max_tokens: int = 700) -> str:
    s = get_settings()
    if s.llm_provider == "ollama":
        r = httpx.post(
            f"{s.ollama_url}/api/chat",
            json={
                "model": s.ollama_model,
                "stream": False,
                "options": {"num_predict": max_tokens, "temperature": 0.2},
                "messages": [
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
            },
            timeout=s.llm_timeout_s,
        )
        r.raise_for_status()
        return r.json()["message"]["content"]

    raise LLMUnavailable("LLM_PROVIDER is 'none'")

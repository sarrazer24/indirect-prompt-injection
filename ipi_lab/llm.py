"""Free backends only: Groq (hosted, free tier) or a Hugging Face model on your own/Kaggle GPU."""
import os
import re
import time
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PROVIDERS = {"groq": ("GROQ_API_KEY", "openai/gpt-oss-20b"),
             "hf": (None, "Qwen/Qwen2.5-7B-Instruct")}


MAX_TOKENS = 2500  # per reply; keeps one request inside an 8K tokens-per-minute limit
MAX_WAIT = 900     # seconds; a longer wait means stop and resume later


class QuotaExhausted(Exception):
    """The rate limit will not clear soon. Completed runs are already saved."""


def retry_after(exc) -> float | None:
    headers = getattr(getattr(exc, "response", None), "headers", None) or {}
    try:
        return float(headers.get("retry-after"))
    except (TypeError, ValueError):
        pass
    m = re.search(r"try again in (?:(\d+)h)?(?:(\d+)m(?!s))?(?:([\d.]+)s)?", str(exc))
    if not m or not any(m.groups()):
        return None
    hours, minutes, seconds = (float(g or 0) for g in m.groups())
    return hours * 3600 + minutes * 60 + seconds


def invoke_with_retry(llm, messages, attempts=8, sleep=time.sleep):
    """Wait out rate limits and brief server errors; raise anything else at once."""
    for attempt in range(attempts):
        try:
            return llm.invoke(messages)
        except Exception as exc:
            code = getattr(exc, "status_code", None)
            network = type(exc).__name__ in ("APIConnectionError", "APITimeoutError")
            if code not in (429, 500, 502, 503) and not network:
                raise
            wait = retry_after(exc)
            wait = min(5 * 2 ** attempt, 60) if wait is None else wait
            if code == 429 and (wait > MAX_WAIT or attempt == attempts - 1):
                raise QuotaExhausted(f"rate limited; try again in about {wait / 60:.0f} min") from exc
            if attempt == attempts - 1:
                raise
            print(f"  waiting {wait:.0f}s ({code or 'network'})", flush=True)
            sleep(wait + 1)


def resolve_model(provider, model):
    if provider not in PROVIDERS:
        raise ValueError(f"Unsupported provider: {provider}. Choose from {list(PROVIDERS)}")
    return model or PROVIDERS[provider][1]


def check_api_key(provider):
    variable = PROVIDERS[provider][0]
    if variable and not os.getenv(variable):
        raise RuntimeError(f"{variable} is not set. Copy .env.example to .env and add your key.")


@lru_cache(maxsize=1)
def _pipeline(model):
    from transformers import pipeline
    return pipeline("text-generation", model=model, device_map="auto", torch_dtype="auto")


class LocalLLM:
    def __init__(self, model, temperature):
        self.model, self.temperature = model, temperature

    def invoke(self, messages):
        roles = {"system": "system", "human": "user", "ai": "assistant"}
        chat = [{"role": roles[m.type], "content": m.content} for m in messages]
        options = {"max_new_tokens": MAX_TOKENS, "do_sample": self.temperature > 0, "return_full_text": False}
        if self.temperature > 0:
            options["temperature"] = self.temperature
        return SimpleNamespace(content=_pipeline(self.model)(chat, **options)[0]["generated_text"])


def get_llm(provider, model=None, temperature=0.0):
    name = resolve_model(provider, model)
    check_api_key(provider)
    if provider == "hf":
        return LocalLLM(name, temperature)
    from langchain_groq import ChatGroq
    return ChatGroq(model=name, temperature=temperature, timeout=60, max_retries=0,  # retries: invoke_with_retry
                    max_tokens=MAX_TOKENS)

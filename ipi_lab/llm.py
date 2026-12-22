"""Free backends only: Groq (hosted, free tier) or a Hugging Face model on your own/Kaggle GPU."""
import os
from functools import lru_cache
from pathlib import Path
from types import SimpleNamespace

from dotenv import load_dotenv

load_dotenv(Path(__file__).resolve().parent.parent / ".env")

PROVIDERS = {"groq": ("GROQ_API_KEY", "openai/gpt-oss-20b"),
             "hf": (None, "Qwen/Qwen2.5-7B-Instruct")}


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
        options = {"max_new_tokens": 1500, "do_sample": self.temperature > 0, "return_full_text": False}
        if self.temperature > 0:
            options["temperature"] = self.temperature
        return SimpleNamespace(content=_pipeline(self.model)(chat, **options)[0]["generated_text"])


def get_llm(provider, model=None, temperature=0.0):
    name = resolve_model(provider, model)
    check_api_key(provider)
    if provider == "hf":
        return LocalLLM(name, temperature)
    from langchain_groq import ChatGroq
    return ChatGroq(model=name, temperature=temperature, timeout=60, max_retries=6)

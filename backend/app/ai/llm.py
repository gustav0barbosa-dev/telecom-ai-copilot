"""Cliente para qualquer API no formato /chat/completions (OpenAI, Gemini, Ollama...)."""

from dataclasses import dataclass

import httpx

from app.config import get_settings


class LLMError(RuntimeError):
    pass


@dataclass
class Completion:
    text: str
    tokens_input: int
    tokens_output: int


def complete(system: str, user: str, transport: httpx.BaseTransport | None = None) -> Completion:
    settings = get_settings()
    headers = {"Authorization": f"Bearer {settings.llm_api_key}"} if settings.llm_api_key else {}
    body = {
        "model": settings.llm_model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        settings.llm_max_tokens_param: settings.llm_max_tokens,
    }
    try:
        with httpx.Client(timeout=settings.llm_timeout_seconds, transport=transport) as client:
            response = client.post(
                settings.llm_base_url.rstrip("/") + "/chat/completions", json=body, headers=headers
            )
            response.raise_for_status()
            data = response.json()
        text = (data["choices"][0]["message"]["content"] or "").strip()
        usage = data.get("usage") or {}
    except (httpx.HTTPError, httpx.InvalidURL, ValueError, KeyError, IndexError, TypeError) as exc:
        # Só o tipo do erro: a mensagem original pode conter dados da requisição.
        raise LLMError(type(exc).__name__) from exc
    if not text:
        raise LLMError("resposta vazia")
    return Completion(text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0))

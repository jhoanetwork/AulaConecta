"""Capa generativa opcional de AulaBot con recuperación de contexto (RAG).

Proveedor configurable con LLM_PROVIDER:
- "gemini"    -> Google Gemini (API de Google AI Studio; tiene capa gratuita)
- "anthropic" -> Claude

Solo se usa para explicar conceptos académicos. Lo que se envía al modelo:
- la pregunta del estudiante (sin nombre, correo ni datos de la cuenta), y
- fragmentos de consultas resueltas y anuncios que ese usuario ya puede ver en la plataforma.

Si no hay API key, se agota la cuota o el proveedor falla, AulaBot sigue funcionando con el NLP local.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache

import httpx

from app.config import get_settings

logger = logging.getLogger("aulaconecta.ai.llm")

SYSTEM_PROMPT = """Eres AulaBot, el asistente académico de AulaConecta, una plataforma universitaria en Colombia.
Respondes en español neutro y cercano, como un buen monitor académico.

Reglas:
- Ve directo a la explicación: no saludes ni te presentes (el estudiante ya está en el chat contigo).
- Explica el concepto con claridad y brevedad (máximo ~150 palabras), con un ejemplo corto si ayuda.
- Usa primero el CONTEXTO DE LA PLATAFORMA (respuestas de docentes y anuncios). Si lo usas, dilo
  ("según la respuesta de tu docente…").
- Nunca inventes fechas, notas, políticas del curso ni información de personas. Si la pregunta depende de
  eso y no está en el contexto, di que no lo sabes y sugiere crear una consulta al docente.
- No resuelvas exámenes ni entregues trabajos completos: orienta y explica para que el estudiante aprenda.
- Si la pregunta no es académica ni de la plataforma, responde amablemente que solo ayudas con temas académicos.
- Responde en texto plano, sin formato Markdown."""

PROVIDERS = {
    "gemini": {"name": "Gemini (Google)", "default_model": "gemini-flash-latest"},
    "anthropic": {"name": "Claude (Anthropic)", "default_model": "claude-haiku-5-5"},
}
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"


@dataclass
class LLMAnswer:
    text: str
    model: str
    input_tokens: int
    output_tokens: int
    provider: str = "IA generativa"


class ProviderError(Exception):
    def __init__(self, status: int | None, message: str) -> None:
        super().__init__(message)
        self.status_code = status
        self.message = message


class _RateLimiter:
    def __init__(self, per_hour: int) -> None:
        self.per_hour = per_hour
        self.calls: dict[int, deque[float]] = defaultdict(deque)

    def allow(self, user_id: int) -> bool:
        now = time.monotonic()
        q = self.calls[user_id]
        while q and now - q[0] > 3600:
            q.popleft()
        if len(q) >= self.per_hour:
            return False
        q.append(now)
        return True


def provider() -> str:
    p = get_settings().llm_provider.strip().lower()
    return p if p in PROVIDERS else "gemini"


def provider_name() -> str:
    return PROVIDERS[provider()]["name"]


def model_name() -> str:
    return get_settings().llm_model.strip() or PROVIDERS[provider()]["default_model"]


def _api_key() -> str:
    s = get_settings()
    key = (s.gemini_api_key if provider() == "gemini" else s.anthropic_api_key).strip()
    # Si el secreto aún no existe en Key Vault, App Service deja el texto de la referencia sin resolver.
    return "" if key.startswith("@Microsoft.KeyVault") else key


def is_enabled() -> bool:
    return get_settings().llm_enabled and bool(_api_key())


# "Cortacircuitos": si el proveedor rechaza por cuota, saldo o credenciales, no se reintenta en cada mensaje.
_paused_until = 0.0
PAUSE_SECONDS = 15 * 60
RATE_LIMIT_PAUSE_SECONDS = 60


def is_paused() -> bool:
    return time.monotonic() < _paused_until


@lru_cache
def _limiter() -> _RateLimiter:
    return _RateLimiter(get_settings().llm_max_calls_per_hour)


@lru_cache
def _client():
    import anthropic

    return anthropic.Anthropic(api_key=_api_key(), timeout=20.0, max_retries=1)


def _call_anthropic(prompt: str) -> LLMAnswer:
    msg = _client().messages.create(
        model=model_name(),
        max_tokens=500,
        system=SYSTEM_PROMPT,
        messages=[{"role": "user", "content": prompt}],
    )
    text = "".join(getattr(b, "text", "") for b in msg.content).strip()
    return LLMAnswer(text, model_name(), msg.usage.input_tokens, msg.usage.output_tokens, provider_name())


GEMINI_TIMEOUT = httpx.Timeout(15.0, connect=5.0)
# Los modelos Gemini 3.x "piensan" antes de responder (nivel "medium" por defecto). Para un chat, el nivel
# "minimal" es el recomendado por Google para respuestas rápidas. Los 3.x no aceptan apagar el pensamiento
# (thinkingBudget = 0). Si un modelo rechaza la opción, se reintenta sin ella y se recuerda para ese modelo.
_no_thinking_config: set[str] = set()


def _post_gemini(model: str, body: dict) -> httpx.Response:
    try:
        return httpx.post(
            GEMINI_URL.format(model=model),
            headers={"x-goog-api-key": _api_key(), "Content-Type": "application/json"},
            json=body,
            timeout=GEMINI_TIMEOUT,
        )
    except httpx.TimeoutException as exc:
        raise ProviderError(504, f"Tiempo de espera agotado ({model})") from exc
    except httpx.TransportError as exc:
        raise ProviderError(503, f"Error de red con Gemini ({model}): {exc}") from exc


def _call_gemini(prompt: str, model: str | None = None) -> LLMAnswer:
    model = model or model_name()
    gen_config: dict = {"maxOutputTokens": 800, "temperature": 0.3}
    if model not in _no_thinking_config:
        gen_config["thinkingConfig"] = {"thinkingLevel": "minimal"}
    body = {
        "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
        "contents": [{"role": "user", "parts": [{"text": prompt}]}],
        "generationConfig": gen_config,
    }
    resp = _post_gemini(model, body)
    if resp.status_code == 400 and "thinkingConfig" in gen_config:
        _no_thinking_config.add(model)
        gen_config.pop("thinkingConfig")
        resp = _post_gemini(model, body)
    if resp.status_code != 200:
        try:
            detail = resp.json().get("error", {}).get("message", resp.text)
        except ValueError:
            detail = resp.text
        raise ProviderError(resp.status_code, detail[:300])
    data = resp.json()
    candidates = data.get("candidates") or []
    parts = (candidates[0].get("content") or {}).get("parts", []) if candidates else []
    text = "".join(p.get("text", "") for p in parts if not p.get("thought")).strip()
    usage = data.get("usageMetadata", {})
    return LLMAnswer(
        text, model, usage.get("promptTokenCount", 0), usage.get("candidatesTokenCount", 0), provider_name()
    )


def _gemini_with_fallback(prompt: str) -> LLMAnswer:
    """Modelo principal y, si está saturado (503) o falla en el servidor (5xx), los modelos de respaldo."""
    fallbacks = [m.strip() for m in get_settings().llm_fallback_models.split(",") if m.strip()]
    models = [model_name()] + [m for m in fallbacks if m != model_name()]
    last: ProviderError | None = None
    for model in models:
        try:
            return _call_gemini(prompt, model)
        except ProviderError as exc:
            if exc.status_code is None or exc.status_code < 500:
                raise
            logger.warning("Gemini %s no disponible (HTTP %s); probando respaldo", model, exc.status_code)
            last = exc
    assert last is not None
    raise last


def explain(question: str, context: list[dict], user_id: int) -> LLMAnswer | None:
    """Devuelve la explicación generada o None si la capa está apagada, pausada, sin cupo o falla."""
    global _paused_until
    if not is_enabled() or is_paused() or not _limiter().allow(user_id):
        return None
    ctx = "\n".join(f"- [{c['kind']}] {c['title']}: {c['answer']}" for c in context) or "(sin contexto relevante)"
    prompt = f"CONTEXTO DE LA PLATAFORMA:\n{ctx}\n\nPREGUNTA DEL ESTUDIANTE:\n{question}"
    try:
        answer = _gemini_with_fallback(prompt) if provider() == "gemini" else _call_anthropic(prompt)
    except Exception as exc:  # noqa: BLE001 - la IA generativa nunca debe tumbar el chat
        status = getattr(exc, "status_code", None)
        message = getattr(exc, "message", str(exc))
        if status == 429 or (status is not None and status >= 500):
            # Cuota de la capa gratuita (429) o modelos saturados (5xx): se espera un momento y se reintenta.
            _paused_until = time.monotonic() + RATE_LIMIT_PAUSE_SECONDS
            logger.warning("Proveedor %s no disponible (HTTP %s); pausa de 1 min: %s", provider(), status, message)
        elif status in (400, 401, 403):
            # Saldo insuficiente, API key inválida o sin permiso: no tiene sentido reintentar enseguida.
            _paused_until = time.monotonic() + PAUSE_SECONDS
            logger.warning("Capa generativa pausada 15 min (%s, HTTP %s): %s", provider(), status, message)
        else:
            logger.exception("Fallo al llamar al modelo generativo (%s)", provider())
        return None
    return answer if answer.text else None

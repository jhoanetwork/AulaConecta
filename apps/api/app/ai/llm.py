"""Capa generativa opcional de AulaBot (Claude, de Anthropic) con recuperación de contexto (RAG).

Solo se usa para explicar conceptos académicos. Lo que se envía al modelo:
- la pregunta del estudiante (sin nombre, correo ni datos de la cuenta), y
- fragmentos de consultas resueltas y anuncios que ese usuario ya puede ver en la plataforma.

Si no hay API key configurada, AulaBot sigue funcionando solo con el NLP local.
"""

from __future__ import annotations

import logging
import time
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import lru_cache

from app.config import get_settings

logger = logging.getLogger("aulaconecta.ai.llm")

SYSTEM_PROMPT = """Eres AulaBot, el asistente académico de AulaConecta, una plataforma universitaria en Colombia.
Respondes en español neutro y cercano, como un buen monitor académico.

Reglas:
- Explica el concepto con claridad y brevedad (máximo ~150 palabras), con un ejemplo corto si ayuda.
- Usa primero el CONTEXTO DE LA PLATAFORMA (respuestas de docentes y anuncios). Si lo usas, dilo
  ("según la respuesta de tu docente…").
- Nunca inventes fechas, notas, políticas del curso ni información de personas. Si la pregunta depende de
  eso y no está en el contexto, di que no lo sabes y sugiere crear una consulta al docente.
- No resuelvas exámenes ni entregues trabajos completos: orienta y explica para que el estudiante aprenda.
- Si la pregunta no es académica ni de la plataforma, responde amablemente que solo ayudas con temas académicos."""


@dataclass
class LLMAnswer:
    text: str
    model: str
    input_tokens: int
    output_tokens: int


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


def _api_key() -> str:
    key = get_settings().anthropic_api_key.strip()
    # Si el secreto aún no existe en Key Vault, App Service deja el texto de la referencia sin resolver.
    return "" if key.startswith("@Microsoft.KeyVault") else key


# "Cortacircuitos": si Anthropic rechaza por saldo o credenciales, no se reintenta en cada mensaje.
_paused_until = 0.0
PAUSE_SECONDS = 15 * 60


def is_enabled() -> bool:
    return get_settings().llm_enabled and bool(_api_key())


def is_paused() -> bool:
    return time.monotonic() < _paused_until


@lru_cache
def _limiter() -> _RateLimiter:
    return _RateLimiter(get_settings().llm_max_calls_per_hour)


@lru_cache
def _client():
    import anthropic

    return anthropic.Anthropic(api_key=_api_key(), timeout=20.0, max_retries=1)


def explain(question: str, context: list[dict], user_id: int) -> LLMAnswer | None:
    """Devuelve la explicación generada o None si la capa está apagada, sin cupo o falla."""
    global _paused_until
    if not is_enabled() or is_paused() or not _limiter().allow(user_id):
        return None
    ctx = "\n".join(f"- [{c['kind']}] {c['title']}: {c['answer']}" for c in context) or "(sin contexto relevante)"
    settings = get_settings()
    try:
        msg = _client().messages.create(
            model=settings.llm_model,
            max_tokens=500,
            system=SYSTEM_PROMPT,
            messages=[
                {
                    "role": "user",
                    "content": f"CONTEXTO DE LA PLATAFORMA:\n{ctx}\n\nPREGUNTA DEL ESTUDIANTE:\n{question}",
                }
            ],
        )
    except Exception as exc:  # noqa: BLE001 - la IA generativa nunca debe tumbar el chat
        status = getattr(exc, "status_code", None)
        if status in (400, 401, 403):
            # Saldo insuficiente, API key inválida o sin permiso: no tiene sentido reintentar enseguida.
            _paused_until = time.monotonic() + PAUSE_SECONDS
            logger.warning("Capa generativa pausada 15 min (HTTP %s): %s", status, getattr(exc, "message", exc))
        else:
            logger.exception("Fallo al llamar al modelo generativo")
        return None
    text = "".join(getattr(b, "text", "") for b in msg.content).strip()
    if not text:
        return None
    return LLMAnswer(text, settings.llm_model, msg.usage.input_tokens, msg.usage.output_tokens)

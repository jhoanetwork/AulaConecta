from datetime import datetime, timedelta

from app.ai import entities, llm
from app.ai.entities import BOGOTA

COURSES = [(1, "Matemáticas II"), (2, "Programación web"), (3, "Comunicación escrita"), (4, "Bases de datos")]
TEACHERS = [(10, "Ana Torres"), (11, "Carlos Mendoza")]


def test_entities_courses_with_aliases_and_typos():
    assert entities.extract("tengo algo de calculo?", COURSES, TEACHERS).course_ids == [1]
    assert entities.extract("cuando entrego el ensayo", COURSES, TEACHERS).course_ids == [3]
    assert entities.extract("duda de sql", COURSES, TEACHERS).course_ids == [4]
    assert entities.extract("algo de programcion", COURSES, TEACHERS).course_ids == [2]  # error de digitación
    assert entities.extract("mis datos personales", COURSES, TEACHERS).course_ids == []


def test_entities_teacher_and_period():
    ent = entities.extract("tutoría con carlos el lunes", COURSES, TEACHERS)
    assert ent.teacher_ids == [11]
    assert ent.period and ent.period.label == "el lunes"
    now = datetime(2026, 11, 21, 15, 0, tzinfo=BOGOTA)  # sábado
    tomorrow = entities.extract_period("qué tengo para mañana", now)
    assert tomorrow.contains(now + timedelta(days=1)) and not tomorrow.contains(now)
    assert entities.extract_period("esta mañana estudié", now) is None


def test_chat_uses_entities(valentina):
    r = valentina.post("/api/ai/chat", json={"message": "tengo algo pendiente de matemáticas?"}).json()
    assert r["intent"] == "entregas" and r["entities"]["cursos"] == ["Matemáticas II"]
    assert all("Matemáticas II" in it["subtitle"] for it in r["items"])
    r = valentina.post("/api/ai/chat", json={"message": "quién es mi profe de bases de datos"}).json()
    assert r["intent"] == "docentes" and "Ana Torres" in r["reply"]


def test_chat_follow_up_uses_context(valentina):
    r = valentina.post("/api/ai/chat", json={"message": "y de matematicas?", "context_intent": "entregas"}).json()
    assert r["intent"] == "entregas" and r["method"] in {"contexto", "modelo", "reglas"}
    assert r["entities"]["cursos"] == ["Matemáticas II"]


def test_chat_new_intents(valentina, ana):
    assert valentina.post("/api/ai/chat", json={"message": "eres una IA?"}).json()["intent"] == "sobre_bot"
    assert valentina.post("/api/ai/chat", json={"message": "dame tips para estudiar"}).json()["intent"] == "estudio"
    mine = valentina.post("/api/ai/chat", json={"message": "qué pasó con mi consulta"}).json()
    assert mine["intent"] == "mis_consultas" and mine["items"]
    teacher = ana.post("/api/ai/chat", json={"message": "estado de mis consultas"}).json()
    assert "por atender" in teacher["reply"]


def test_llm_disabled_without_key(valentina):
    assert llm.is_enabled() is False
    r = valentina.post("/api/ai/chat", json={"message": "explícame qué es una api rest"}).json()
    assert r["intent"] == "duda_academica" and r["generated_by"] is None


def test_llm_answer_with_rag(valentina, monkeypatch):
    captured = {}

    def fake_explain(question, context, user_id):
        captured["question"], captured["context"] = question, context
        return llm.LLMAnswer("Una API REST expone recursos por HTTP…", "claude-test", 10, 20)

    monkeypatch.setattr(llm, "explain", fake_explain)
    r = valentina.post("/api/ai/chat", json={"message": "cómo hago fetch con async await"}).json()
    assert r["generated_by"] == "IA generativa"
    assert r["reply"].startswith("Una API REST")
    # RAG: se envían fragmentos de la plataforma, nunca datos de la cuenta.
    assert captured["context"] and "fetch" in captured["context"][0]["title"].lower()
    assert "valentina" not in str(captured).lower()


def test_llm_ignores_unresolved_keyvault_reference(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "gemini_api_key", "@Microsoft.KeyVault(VaultName=kv;SecretName=x)")
    assert llm.is_enabled() is False


def test_llm_pauses_after_billing_error(monkeypatch):
    from app.config import get_settings

    class FakeError(Exception):
        status_code = 400
        message = "Your credit balance is too low"

    class FakeClient:
        class messages:  # noqa: N801
            @staticmethod
            def create(**_):
                raise FakeError()

    monkeypatch.setattr(get_settings(), "llm_provider", "anthropic")
    monkeypatch.setattr(get_settings(), "anthropic_api_key", "sk-ant-test")
    monkeypatch.setattr(llm, "_client", lambda: FakeClient())
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    assert llm.explain("¿qué es una derivada?", [], user_id=1) is None
    assert llm.is_paused()
    assert llm.explain("¿qué es una integral?", [], user_id=1) is None  # no vuelve a llamar


class _FakeResponse:
    def __init__(self, status, payload):
        self.status_code, self._payload, self.text = status, payload, str(payload)

    def json(self):
        return self._payload


def test_gemini_provider_builds_request_and_parses(monkeypatch):
    from app.config import get_settings

    sent = {}

    def fake_post(url, headers, json, timeout):
        sent.update(url=url, headers=headers, body=json)
        return _FakeResponse(
            200,
            {
                "candidates": [{"content": {"parts": [{"text": "La derivada mide el cambio instantáneo."}]}}],
                "usageMetadata": {"promptTokenCount": 120, "candidatesTokenCount": 30},
            },
        )

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    ans = llm.explain("¿qué es una derivada?", [{"kind": "consulta", "title": "Regla", "answer": "..."}], user_id=7)
    assert ans and ans.provider == "Gemini (Google)" and ans.text.startswith("La derivada")
    assert sent["url"].endswith("/models/gemini-flash-latest:generateContent")
    assert sent["headers"]["x-goog-api-key"] == "AQ.test-key"
    assert "PREGUNTA DEL ESTUDIANTE" in sent["body"]["contents"][0]["parts"][0]["text"]


def test_gemini_rate_limit_pauses_briefly(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: _FakeResponse(429, {"error": {"message": "quota"}}))
    assert llm.explain("hola", [], user_id=8) is None
    assert llm.is_paused()


def test_gemini_falls_back_when_model_overloaded(monkeypatch):
    from app.config import get_settings

    calls = []

    def fake_post(url, headers, json, timeout):
        calls.append(url)
        if "gemini-flash-latest" in url:
            return _FakeResponse(503, {"error": {"message": "This model is currently experiencing high demand."}})
        return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "Respuesta del respaldo"}]}}]})

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    ans = llm.explain("¿qué es una integral?", [], user_id=9)
    assert ans and ans.text == "Respuesta del respaldo" and ans.model == "gemini-flash-lite-latest"
    assert len(calls) == 2 and not llm.is_paused()


def test_gemini_all_models_overloaded_pauses_briefly(monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm.httpx, "post", lambda *a, **k: _FakeResponse(503, {"error": {"message": "busy"}}))
    assert llm.explain("hola", [], user_id=10) is None
    assert llm.is_paused()


def test_gemini_timeout_uses_fallback(monkeypatch):
    import httpx

    from app.config import get_settings

    def fake_post(url, headers, json, timeout):
        if "gemini-flash-latest" in url:
            raise httpx.ReadTimeout("The read operation timed out")
        assert json["generationConfig"]["thinkingConfig"] == {"thinkingBudget": 0}
        return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "Un JOIN combina filas."}]}}]})

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    ans = llm.explain("explícame un JOIN", [], user_id=11)
    assert ans and ans.text == "Un JOIN combina filas." and ans.model == "gemini-flash-lite-latest"


def test_gemini_retries_without_thinking_config(monkeypatch):
    from app.config import get_settings

    bodies = []

    def fake_post(url, headers, json, timeout):
        bodies.append(dict(json["generationConfig"]))
        if "thinkingConfig" in json["generationConfig"]:
            return _FakeResponse(400, {"error": {"message": "thinking_budget is not supported by this model"}})
        return _FakeResponse(200, {"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    monkeypatch.setattr(get_settings(), "llm_provider", "gemini")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "AQ.test-key")
    monkeypatch.setattr(llm, "_paused_until", 0.0)
    monkeypatch.setattr(llm, "_no_thinking_config", set())
    monkeypatch.setattr(llm.httpx, "post", fake_post)
    assert llm.explain("hola", [], user_id=12).text == "ok"
    assert "thinkingConfig" in bodies[0] and "thinkingConfig" not in bodies[1]

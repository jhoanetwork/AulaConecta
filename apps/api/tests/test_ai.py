from app.ai import engine


def test_normalize_and_signals():
    assert engine.normalize("¿Mañana el PARCIAL?") == "manana el parcial"
    assert "hoy" in engine.urgency_signals("La entrega vence hoy")


def test_models_train_and_report_metrics():
    for model in (engine.intent_model(), engine.urgency_model(), engine.course_model()):
        assert model.accuracy is not None and model.accuracy > 0.4
        assert model.vocabulary_size > 100


def test_hybrid_urgency():
    pred, signals, method = engine.predict_urgency("El parcial es mañana y no entiendo las integrales")
    assert pred.label == "alta" and "manana" in signals
    assert method in {"modelo", "hibrido"}
    low, _, _ = engine.predict_urgency("¿Me recomienda libros para leer en vacaciones?")
    assert low.label != "alta"


def test_assist_suggests_course_urgency_and_similar(valentina):
    r = valentina.post("/api/ai/consultation-assist", json={"text": "Me sale error de CORS cuando hago fetch a la API"})
    data = r.json()
    assert r.status_code == 200 and data["ready"]
    assert data["course"]["name"] == "Programación web" and data["course"]["id"]
    assert data["urgency"]["label"] in {"alta", "media", "baja"}
    assert any("CORS" in s["title"] for s in data["similar"])
    assert valentina.post("/api/ai/consultation-assist", json={"text": "hola"}).json() == {"ready": False}


def test_assist_respects_privacy(daniel, valentina):
    # La consulta privada de otra persona no debe aparecer como sugerencia.
    courses = valentina.get("/api/courses").json()
    web = next(c for c in courses if c["name"] == "Programación web")
    c = valentina.post(
        "/api/consultations",
        json={
            "course_id": web["id"],
            "title": "Problema privado con mi cuenta GitHub",
            "body": "Token de GitHub privado",
            "is_public": False,
        },
    ).json()
    assert c["ai_urgency"] in {"alta", "media", "baja"}
    data = daniel.post(
        "/api/ai/consultation-assist", json={"text": "Problema privado con mi cuenta GitHub token"}
    ).json()
    assert all(s["id"] != c["id"] for s in data.get("similar", []) if s["kind"] == "consulta")


def test_chatbot_intents(valentina):
    cases = {
        "hola aulabot": "saludo",
        "¿qué tareas tengo pendientes?": "entregas",
        "¿cuándo es mi tutoría?": "tutorias",
        "¿hay anuncios nuevos?": "anuncios",
    }
    for message, intent in cases.items():
        r = valentina.post("/api/ai/chat", json={"message": message}).json()
        assert r["intent"] == intent, (message, r)
        assert r["reply"]
    duda = valentina.post("/api/ai/chat", json={"message": "cómo hago fetch con async await"}).json()
    assert duda["intent"] == "duda_academica"
    assert duda["items"] and "fetch" in duda["items"][0]["title"].lower()


def test_insights_only_for_staff(valentina, ana):
    valentina.post("/api/ai/chat", json={"message": "hola"})
    valentina.post("/api/ai/feedback", json={"kind": "sugerencia_util"})
    assert valentina.get("/api/ai/insights").status_code == 403
    data = ana.get("/api/ai/insights").json()
    assert data["conversaciones_aulabot"] >= 1
    assert data["dudas_resueltas_por_sugerencia"] >= 1
    assert ana.get("/api/ai/model").json()["datos_externos"] is False  # sin API key en pruebas


def test_urgent_consultation_notifies_teacher(valentina, ana):
    courses = valentina.get("/api/courses").json()
    web = next(c for c in courses if c["name"] == "Programación web")
    r = valentina.post(
        "/api/consultations",
        json={
            "course_id": web["id"],
            "title": "El despliegue falla y la entrega es hoy",
            "body": "Urgente: no puedo subir el proyecto web y cierra a medianoche",
        },
    ).json()
    assert r["ai_urgency"] == "alta"
    titles = [n["title"] for n in ana.get("/api/notifications").json()]
    assert any(t.startswith("🔴 Urgente") for t in titles)

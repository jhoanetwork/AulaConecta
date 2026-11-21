from datetime import UTC, datetime, timedelta


def test_student_dashboard(valentina):
    data = valentina.get("/api/dashboard").json()
    assert data["role"] == "estudiante"
    assert data["stats"]["cursos_activos"] == 4
    assert data["stats"]["promedio_general"] == 4.5
    courses = valentina.get("/api/courses").json()
    assert {c["name"] for c in courses} >= {"Matemáticas II", "Programación web"}
    assert all(c["progress"] is not None for c in courses)


def test_teacher_dashboard(ana):
    data = ana.get("/api/dashboard").json()
    assert data["stats"]["cursos_a_cargo"] == 2
    assert data["stats"]["por_calificar"] >= 1
    assert len(data["performance"]) == 2
    assert ana.get("/api/submissions/to-review").json()


def test_messaging_flow(valentina, ana):
    convs = valentina.get("/api/conversations").json()
    direct = next(c for c in convs if c["title"] == "Ana Torres")
    assert any(c["is_group"] for c in convs)  # grupos de curso automáticos

    r = valentina.post(f"/api/conversations/{direct['id']}/messages", json={"body": "¿Profe, puedo enviar el avance?"})
    assert r.status_code == 201
    ana_convs = ana.get("/api/conversations").json()
    assert next(c for c in ana_convs if c["id"] == direct["id"])["unread"] >= 1
    assert ana.get("/api/notifications/unread-count").json()["count"] >= 1

    msgs = ana.get(f"/api/conversations/{direct['id']}/messages").json()
    assert msgs[-1]["body"] == "¿Profe, puedo enviar el avance?"


def test_cannot_read_foreign_conversation(valentina, daniel):
    direct = next(c for c in valentina.get("/api/conversations").json() if c["title"] == "Ana Torres")
    assert daniel.get(f"/api/conversations/{direct['id']}/messages").status_code == 404


def test_start_conversation_only_with_shared_course(valentina, daniel):
    contacts = valentina.get("/api/contacts").json()
    carlos = next(c for c in contacts if c["full_name"] == "Carlos Mendoza")
    r = valentina.post("/api/conversations", json={"user_id": carlos["id"]})
    assert r.status_code == 201
    assert valentina.post("/api/conversations", json={"user_id": 99999}).status_code == 404


def test_announcements(valentina, ana, carlos):
    courses = ana.get("/api/courses").json()
    web = next(c for c in courses if c["name"] == "Programación web")
    r = ana.post(
        "/api/announcements",
        json={"title": "Clase cancelada", "body": "No hay clase el jueves.", "course_id": web["id"]},
    )
    assert r.status_code == 201

    # docente no publica en curso ajeno ni anuncios institucionales
    assert (
        carlos.post("/api/announcements", json={"title": "Hack", "body": "x", "course_id": web["id"]}).status_code
        == 404
    )
    assert carlos.post("/api/announcements", json={"title": "Institucional", "body": "x"}).status_code == 403
    # estudiante no publica
    assert (
        valentina.post("/api/announcements", json={"title": "Hola", "body": "x", "course_id": web["id"]}).status_code
        == 403
    )

    unread = valentina.get("/api/announcements", params={"filter": "no_leidos"}).json()
    ann = next(a for a in unread if a["title"] == "Clase cancelada")
    assert valentina.post(f"/api/announcements/{ann['id']}/read").status_code == 204
    unread_after = valentina.get("/api/announcements", params={"filter": "no_leidos"}).json()
    assert all(a["id"] != ann["id"] for a in unread_after)
    assert valentina.get("/api/announcements/events").json()


def test_consultation_flow(valentina, ana, daniel):
    courses = valentina.get("/api/courses").json()
    web = next(c for c in courses if c["name"] == "Programación web")
    r = valentina.post(
        "/api/consultations",
        json={
            "course_id": web["id"],
            "title": "Duda con fetch y CORS",
            "body": "Me sale error de CORS al consumir la API.",
        },
    )
    assert r.status_code == 201
    cid = r.json()["id"]
    assert r.json()["code"].startswith("AC-")

    assert (
        ana.post("/api/consultations", json={"course_id": web["id"], "title": "xxxxx", "body": "yyyyy"}).status_code
        == 403
    )
    assert (
        ana.post(f"/api/consultations/{cid}/replies", json={"body": "Revisa los headers del servidor."}).status_code
        == 201
    )
    detail = valentina.get(f"/api/consultations/{cid}").json()
    assert detail["status"] == "en_revision"
    assert detail["replies"][0]["author"]["full_name"] == "Ana Torres"

    assert (
        valentina.patch(f"/api/consultations/{cid}/status", json={"status": "resuelta"}).json()["status"] == "resuelta"
    )
    summary = valentina.get("/api/consultations/summary").json()
    assert summary["todas"] == summary["abiertas"] + summary["resueltas"]
    # compañero de curso ve consultas públicas en "comunidad"
    community = daniel.get("/api/consultations", params={"scope": "comunidad"}).json()
    assert any(c["id"] == cid for c in community)


def test_tutoring_flow(valentina, ana, carlos):
    courses = valentina.get("/api/courses").json()
    web = next(c for c in courses if c["name"] == "Programación web")
    teacher_id = web["teacher"]["id"]
    slots = valentina.get("/api/tutoring/slots", params={"teacher_id": teacher_id}).json()
    assert slots
    slot = slots[-1]

    r = valentina.post(
        "/api/tutoring/bookings", json={"slot_id": slot["id"], "course_id": web["id"], "reason": "Repasar JS"}
    )
    assert r.status_code == 201
    bid = r.json()["id"]
    # el mismo horario ya no está disponible
    assert (
        valentina.post("/api/tutoring/bookings", json={"slot_id": slot["id"], "course_id": web["id"]}).status_code
        == 409
    )
    # otro docente no gestiona la tutoría
    assert carlos.post(f"/api/tutoring/bookings/{bid}/decision", json={"action": "aceptar"}).status_code == 404

    new_time = (datetime.now(UTC) + timedelta(days=6)).replace(microsecond=0).isoformat()
    r = ana.post(f"/api/tutoring/bookings/{bid}/decision", json={"action": "proponer", "proposed_starts_at": new_time})
    assert r.json()["status"] == "reprogramada"
    r = valentina.post(f"/api/tutoring/bookings/{bid}/respond", json={"accept": True})
    assert r.json()["status"] == "aceptada"


def test_teacher_publishes_slot(ana, valentina):
    start = datetime.now(UTC) + timedelta(days=2)
    r = ana.post(
        "/api/tutoring/slots",
        json={"starts_at": start.isoformat(), "ends_at": (start + timedelta(hours=1)).isoformat()},
    )
    assert r.status_code == 201
    assert (
        valentina.post(
            "/api/tutoring/slots", json={"starts_at": start.isoformat(), "ends_at": start.isoformat()}
        ).status_code
        == 403
    )


def test_attachments(valentina, daniel):
    r = valentina.post("/api/files", files={"file": ("avance.pdf", b"%PDF-1.4 demo", "application/pdf")})
    assert r.status_code == 201
    att = r.json()
    assert valentina.get(f"/api/files/{att['id']}").content == b"%PDF-1.4 demo"
    # otro estudiante no puede descargarlo si no está compartido
    assert daniel.get(f"/api/files/{att['id']}").status_code == 404
    # tipo no permitido
    bad = valentina.post("/api/files", files={"file": ("x.exe", b"MZ", "application/x-msdownload")})
    assert bad.status_code == 415

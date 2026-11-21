def test_health(anon):
    r = anon.get("/api/health")
    assert r.status_code == 200
    assert r.json()["database"] == "ok"


def test_login_sets_httponly_cookie(anon):
    r = anon.post(
        "/api/auth/login", json={"email": "valentina.lopez@aulaconecta.edu.co", "password": "AulaConecta2026!"}
    )
    assert r.status_code == 200
    assert r.json()["role"] == "estudiante"
    assert "httponly" in r.headers["set-cookie"].lower()
    assert "password" not in r.text and "hash" not in r.text


def test_login_wrong_password(anon):
    r = anon.post("/api/auth/login", json={"email": "valentina.lopez@aulaconecta.edu.co", "password": "malo"})
    assert r.status_code == 401


def test_login_role_mismatch(anon):
    r = anon.post(
        "/api/auth/login",
        json={"email": "valentina.lopez@aulaconecta.edu.co", "password": "AulaConecta2026!", "role": "docente"},
    )
    assert r.status_code == 403


def test_login_rate_limit(anon):
    for _ in range(5):
        anon.post("/api/auth/login", json={"email": "x@aulaconecta.edu.co", "password": "nope"})
    r = anon.post("/api/auth/login", json={"email": "x@aulaconecta.edu.co", "password": "nope"})
    assert r.status_code == 429


def test_protected_requires_session(anon):
    assert anon.get("/api/auth/me").status_code == 401
    assert anon.get("/api/dashboard").status_code == 401


def test_register_creates_student_only(anon):
    r = anon.post(
        "/api/auth/register",
        json={"email": "nuevo@aulaconecta.edu.co", "full_name": "Nuevo Estudiante", "password": "ClaveSegura1"},
    )
    assert r.status_code == 201
    assert r.json()["role"] == "estudiante"
    assert anon.get("/api/auth/me").json()["email"] == "nuevo@aulaconecta.edu.co"


def test_logout(valentina):
    assert valentina.post("/api/auth/logout").status_code == 204
    valentina.cookies.clear()
    assert valentina.get("/api/auth/me").status_code == 401

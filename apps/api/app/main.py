import logging

from fastapi import APIRouter, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import text

from app.config import get_settings
from app.db import SessionLocal
from app.routers import ai, announcements, auth, consultations, courses, files, messages, notifications, tutoring

settings = get_settings()
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
logger = logging.getLogger("aulaconecta")
# El SDK de Azure registra cada envío de telemetría en INFO y llena el log; solo nos interesan advertencias.
for noisy in ("azure.core.pipeline.policies.http_logging_policy", "azure.monitor.opentelemetry.exporter", "httpx"):
    logging.getLogger(noisy).setLevel(logging.WARNING)

if settings.applicationinsights_connection_string:
    from azure.monitor.opentelemetry import configure_azure_monitor

    configure_azure_monitor(connection_string=settings.applicationinsights_connection_string)

if settings.is_production_like:
    # Precarga los modelos de IA en segundo plano para que la primera consulta no espere el entrenamiento.
    import threading

    from app.ai import engine as _ai

    threading.Thread(target=lambda: (_ai.intent_model(), _ai.urgency_model()), daemon=True).start()

app = FastAPI(
    title="AulaConecta API",
    version="0.1.0",
    docs_url="/api/docs",
    redoc_url=None,
    openapi_url="/api/openapi.json",
)


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    response.headers.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
    if settings.cookie_secure:
        response.headers.setdefault("Strict-Transport-Security", "max-age=31536000; includeSubDomains")
    return response


api = APIRouter(prefix="/api")


@api.get("/health", tags=["salud"])
def health() -> dict:
    try:
        with SessionLocal() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok", "database": "ok"}
    except Exception:  # noqa: BLE001
        logger.exception("Health check: la base de datos no responde")
        return JSONResponse({"status": "degraded", "database": "error"}, status_code=503)


for r in (auth, courses, messages, announcements, consultations, tutoring, notifications, files, ai):
    api.include_router(r.router)
app.include_router(api)


# ---------------- Frontend (build de React copiado en app/static) ----------------
static_dir = settings.static_dir
if static_dir.exists():
    if (static_dir / "assets").exists():
        app.mount("/assets", StaticFiles(directory=static_dir / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa(full_path: str):
        if full_path.startswith("api/"):
            return JSONResponse({"detail": "No encontrado"}, status_code=404)
        candidate = (static_dir / full_path).resolve()
        if full_path and candidate.is_file() and static_dir.resolve() in candidate.parents:
            return FileResponse(candidate)
        return FileResponse(static_dir / "index.html")

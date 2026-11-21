# AulaConecta

Plataforma web que centraliza la comunicación entre docentes y estudiantes: **mensajería, anuncios, consultas
académicas y tutorías** en un solo lugar, con notificaciones para que nada se pierda.

Proyecto académico — Ingeniería de Sistemas, Fundación Universitaria del Área Andina (2026).

| | |
|---|---|
| Frontend | React + TypeScript + Vite + Tailwind (`apps/web`) |
| Backend | FastAPI + SQLAlchemy + Alembic, Python 3.12 (`apps/api`) |
| Base de datos | PostgreSQL 16 |
| Nube | Azure App Service, PostgreSQL Flexible Server, Blob Storage, Key Vault, App Insights |
| IaC | Terraform (`infra/`) con estado remoto y tags obligatorios |
| CI/CD | GitHub Actions con OIDC (sin secretos de Azure) |

Arquitectura y decisiones: [`docs/arquitectura.md`](docs/arquitectura.md) · Despliegue: [`docs/despliegue.md`](docs/despliegue.md) ·
Mockups: [`docs/mockups/`](docs/mockups/)

## Funcionalidades
- **Inicio de sesión** con correo institucional y perfil (estudiante / docente).
- **Panel del estudiante:** cursos y progreso, tareas pendientes, promedio, agenda y entregas próximas.
- **Panel del docente:** cursos a cargo, entregas por calificar, rendimiento por curso y consultas recientes.
- **Mensajería** 1:1 y por grupo de curso, con adjuntos y conteo de no leídos.
- **Anuncios** por curso o institucionales, destacados, importantes, guardados y próximos eventos.
- **Consultas académicas** con estados (abierta → en revisión → resuelta), respuestas y comunidad.
- **Tutorías:** el docente publica disponibilidad; el estudiante reserva; el docente acepta, rechaza o propone otro horario.
- **Notificaciones** in-app para cada una de estas acciones.

## Correr en local

**Opción A — todo con Docker** (http://localhost:8000):
```bash
docker compose up --build
```

**Opción B — modo desarrollo con recarga en caliente:**
```bash
docker compose up -d db                      # solo PostgreSQL
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload                # API en :8000 (docs en /api/docs)

cd ../web && npm install && npm run dev      # web en http://localhost:5173
```
Usuarios demo en local: `valentina.lopez@aulaconecta.edu.co` (estudiante) y `ana.torres@aulaconecta.edu.co`
(docente), contraseña `AulaConecta2026!` (solo local; en Azure es aleatoria y vive en Key Vault).

## Pruebas
```bash
cd apps/api && ruff check . && pytest       # 18 pruebas: auth, permisos por rol y cada módulo
cd apps/web && npm run lint && npm run build
```

## Equipo
- Duvan Felipe Pava Bustos
- Jhostyn Aldewis Rivas Ibarguen
- Styven Alexander Rojas Montalvo
- Jose de los Santos Solorzano Suarez
- Jhoan Sebastian Guerra Zapata

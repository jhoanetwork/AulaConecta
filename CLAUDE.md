# AulaConecta — Contexto del proyecto para Claude Code

## Qué es
AulaConecta es una plataforma web que centraliza la comunicación académica entre docentes y estudiantes
(proyecto universitario, Ingeniería de Sistemas, Areandina). Resuelve la problemática "falta de comunicación
efectiva entre docentes y estudiantes": la información se dispersa entre correos, grupos y comunicados verbales.

Los mockups de referencia están en `docs/mockups/` (login, panel estudiante, panel docente, mensajería,
anuncios, consultas académicas, tutorías). La UI debe parecerse a ellos: paleta índigo/violeta (#4F46E5),
acentos verdes, tarjetas blancas con bordes redondeados, sidebar izquierdo, tipografía sans moderna.

## Arquitectura (decisiones tomadas)
- **Una sola Web App** (App Service Linux, Python) sirve la API en `/api/*` y el build de React en `/`.
  Motivo: mismo origen → cookies de sesión sin problemas de terceros, sin CORS y un solo recurso que pagar.
- PostgreSQL Flexible Server B1ms, Blob Storage para adjuntos, Key Vault (RBAC), Log Analytics + App Insights,
  SignalR Free opcional (`enable_signalr`), Budget con alertas.
- Migraciones Alembic al arrancar la app (`startup.sh`), así el pipeline no necesita llegar a la BD.
- Ver `docs/arquitectura.md`.

## Perfiles y módulos
- **Roles:** `estudiante`, `docente`, `admin`.
- **Auth:** correo institucional + contraseña (argon2), JWT en cookie httpOnly/secure/SameSite=Lax.
- **Módulos:** dashboard por rol, mensajería (1:1 y por curso), anuncios, consultas académicas
  (`abierta` → `en_revision` → `resuelta`), tutorías (disponibilidad del docente + reserva + aceptar/reprogramar),
  notificaciones in-app y adjuntos.

## Estructura del repo
```
apps/api      FastAPI + SQLAlchemy 2 + Alembic (Python 3.12)
apps/web      React + TypeScript + Vite + Tailwind
infra/        Terraform (raíz única, un archivo por servicio) + environments/<env>.tfvars
infra/bootstrap  Estado remoto + identidad de GitHub (se ejecuta una vez, a mano)
.github/      Workflows de CI/CD (OIDC, sin secretos de Azure)
docs/         Arquitectura, CI/CD, mockups
```

## Restricciones de la suscripción (Azure for Students)
- Hay una Azure Policy de **regiones permitidas**: correr `scripts/check-allowed-regions.sh` y usar solo una
  de esas regiones en `infra/environments/<env>.tfvars`.
- **No usar Azure Static Web Apps** (choca con la policy de regiones).
- **No usar App Registrations / Service Principals**: GitHub entra con una User-Assigned Managed Identity
  con credencial federada (OIDC).
- SKUs mínimos: App Service Plan Linux B1, PostgreSQL Standard_B1ms 32 GB sin HA.
  Nada de Front Door, Application Gateway, Defender de pago ni Private Endpoints en esta fase.

## Convenciones de IaC (obligatorias)
- **Naming (CAF):** `<abrev>-aulaconecta-<entorno>-<región corta>` (`rg-`, `asp-`, `app-`, `psql-`, `kv-`,
  `log-`, `appi-`, `sigr-`). Storage y Key Vault llevan sufijo aleatorio para ser únicos globalmente.
- **Tags en todos los recursos** (definidos en `infra/locals.tf`, `local.tags`):
  `proyecto`, `entorno`, `propietario`, `equipo`, `centro-costo`, `gestionado-por`, `repositorio`,
  `clasificacion-datos`. Nunca tags con `timestamp()`.
- Versiones de providers fijadas; `terraform fmt` y `validate` deben pasar; checkov se revisa en CI.
- Ningún secreto en el repo: contraseñas con `random_password` → Key Vault → Key Vault references.

## Seguridad (baseline)
- App Service: HTTPS only, TLS ≥ 1.2, FTP deshabilitado, always_on, identidad administrada,
  settings sensibles como Key Vault references, health check `/api/health`.
- Key Vault RBAC, soft delete + purge protection. Storage sin acceso público ni claves compartidas
  (la app usa su identidad con `Storage Blob Data Contributor`).
- PostgreSQL con SSL obligatorio; firewall: servicios de Azure + IPs por variable.
- API: validación Pydantic, autorización por rol en cada endpoint, rate limit en login, tipos y tamaño de
  adjuntos limitados, sin datos personales en logs.

## Forma de trabajar
- Cambios por PR; commits con Conventional Commits (`feat:`, `fix:`, `infra:`, `ci:`, `docs:`).
- Explicaciones en español con pasos verificables. Código en inglés, textos de UI en español.
- Antes de cerrar un cambio: `pytest` y `ruff` en la API; `npm run build` y `npm run lint` en la web.

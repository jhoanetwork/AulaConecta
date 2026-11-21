#!/usr/bin/env bash
# Comando de arranque en Azure App Service (app_command_line = "bash startup.sh").
set -euo pipefail

echo "Aplicando migraciones..."
python -m alembic upgrade head

if [[ "${SEED_DEMO:-false}" == "true" ]]; then
  echo "Sembrando datos de demostración (solo si la base está vacía)..."
  python -m app.seed
fi

exec gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers "${WEB_CONCURRENCY:-2}" \
  --bind "0.0.0.0:${PORT:-8000}" \
  --timeout 120 \
  --access-logfile -

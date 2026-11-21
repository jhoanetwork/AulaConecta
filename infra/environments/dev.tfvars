# Entorno dev. subscription_id y owner_email llegan por TF_VAR_* (variables del repo en GitHub)
# o por un terraform.tfvars local; no se guardan aquí.
environment = "dev"

# CAMBIAR por una región permitida: bash scripts/check-allowed-regions.sh
location = "eastus2"

app_service_sku    = "B1"
enable_signalr     = false
enable_budget      = true
monthly_budget_usd = 20

# IPs que pueden entrar directo a PostgreSQL (tu IP de casa para usar psql/DBeaver).
# postgres_allowed_ips = { casa-sebas = "x.x.x.x" }

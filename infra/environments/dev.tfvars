# Entorno dev. subscription_id y owner_email llegan por TF_VAR_* (variables del repo en GitHub)
# o por un terraform.tfvars local; no se guardan aquí.
environment = "dev"

# Regiones permitidas en la suscripción: eastus, chilecentral, westus, southcentralus, brazilsouth.
location = "westus" # eastus y southcentralus: PostgreSQL restringido; scus sin cuota de App Service (scripts/probe-regions.ps1)

app_service_sku    = "B1"
enable_signalr     = false
enable_budget      = true
monthly_budget_usd = 20

# IPs que pueden entrar directo a PostgreSQL (tu IP de casa para usar psql/DBeaver).
# postgres_allowed_ips = { casa-sebas = "x.x.x.x" }

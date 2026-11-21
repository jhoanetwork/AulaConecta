locals {
  project      = "aulaconecta"
  region_short = lookup(var.region_short_names, var.location, substr(replace(var.location, "/[^a-z0-9]/", ""), 0, 6))
  name_suffix  = "${local.project}-${var.environment}-${local.region_short}"

  postgres_location = var.postgres_location != "" ? var.postgres_location : var.location

  # Nombres con unicidad global (sin guiones / longitud limitada).
  storage_name   = substr("st${local.project}${var.environment}${random_string.suffix.result}", 0, 24)
  key_vault_name = substr("kv-${local.project}-${var.environment}-${random_string.suffix.result}", 0, 24)

  tags = {
    proyecto            = local.project
    entorno             = var.environment
    propietario         = var.owner_email
    equipo              = "areandina-ing-sistemas-6A"
    centro-costo        = "azure-for-students"
    gestionado-por      = "terraform"
    repositorio         = var.repository_url
    clasificacion-datos = "interna"
  }
}

resource "random_string" "suffix" {
  length  = 5
  upper   = false
  special = false

  # Si cambia la región se generan nombres nuevos: Key Vault queda en soft-delete 7 días y
  # reservaría el nombre anterior.
  keepers = {
    location = var.location
  }
}

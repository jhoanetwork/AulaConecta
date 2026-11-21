# -----------------------------------------------------------------------------
# Bootstrap de AulaConecta
# Se ejecuta UNA sola vez, a mano, con `az login` de la cuenta de estudiante.
# Crea:
#   1. El Storage Account donde vive el estado remoto de Terraform.
#   2. La identidad administrada que usa GitHub Actions (OIDC, sin secretos).
#   3. Los roles mínimos para que esa identidad despliegue la infraestructura.
# El estado de este bootstrap queda LOCAL (terraform.tfstate en esta carpeta, ignorado por git).
# -----------------------------------------------------------------------------

terraform {
  required_version = ">= 1.9.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.14"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "azurerm" {
  features {}
  subscription_id     = var.subscription_id
  storage_use_azuread = true
}

data "azurerm_subscription" "current" {}
data "azurerm_client_config" "current" {}

locals {
  region_short = lookup(var.region_short_names, var.location, substr(replace(var.location, "/[^a-z0-9]/", ""), 0, 6))

  tags = {
    proyecto            = "aulaconecta"
    entorno             = "compartido"
    propietario         = var.owner_email
    equipo              = "areandina-ing-sistemas-6A"
    centro-costo        = "azure-for-students"
    gestionado-por      = "terraform-bootstrap"
    repositorio         = "https://github.com/${var.github_repository}"
    clasificacion-datos = "interna"
  }

  # IDs de roles integrados de Azure que la identidad de GitHub puede asignar (y nada más).
  delegable_roles = {
    key_vault_secrets_user        = "4633458b-17de-408a-b874-0445c86b69e6"
    key_vault_secrets_officer     = "b86a8fe4-44ce-4948-aee5-eccb2c155cd7"
    storage_blob_data_contributor = "ba92f5b4-2d11-453d-a403-e96b0029c9fe"
  }
  delegable_role_list = join(", ", values(local.delegable_roles))
}

resource "random_string" "suffix" {
  length  = 5
  upper   = false
  special = false
}

# ----------------------------- Estado remoto ---------------------------------
resource "azurerm_resource_group" "tfstate" {
  name     = "rg-aulaconecta-tfstate-${local.region_short}"
  location = var.location
  tags     = local.tags
}

resource "azurerm_storage_account" "tfstate" {
  name                            = "staulaconectatf${random_string.suffix.result}"
  resource_group_name             = azurerm_resource_group.tfstate.name
  location                        = azurerm_resource_group.tfstate.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  min_tls_version                 = "TLS1_2"
  https_traffic_only_enabled      = true
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  default_to_oauth_authentication = true

  blob_properties {
    versioning_enabled = true

    delete_retention_policy {
      days = 14
    }

    container_delete_retention_policy {
      days = 14
    }
  }

  tags = local.tags
}

resource "azurerm_storage_container" "tfstate" {
  name                  = "tfstate"
  storage_account_id    = azurerm_storage_account.tfstate.id
  container_access_type = "private"
}

# Quien ejecuta el bootstrap también necesita leer/escribir el estado (para correr plan local si quiere).
resource "azurerm_role_assignment" "tfstate_current_user" {
  scope                = azurerm_storage_account.tfstate.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = data.azurerm_client_config.current.object_id
}

# ------------------------ Identidad de GitHub (OIDC) -------------------------
resource "azurerm_user_assigned_identity" "github" {
  name                = "id-aulaconecta-github-${local.region_short}"
  resource_group_name = azurerm_resource_group.tfstate.name
  location            = azurerm_resource_group.tfstate.location
  tags                = local.tags
}

locals {
  federated_subjects = merge(
    {
      "rama-main"    = "repo:${var.github_repository}:ref:refs/heads/main"
      "pull-request" = "repo:${var.github_repository}:pull_request"
    },
    { for env in var.github_environments : "environment-${env}" => "repo:${var.github_repository}:environment:${env}" }
  )
}

resource "azurerm_federated_identity_credential" "github" {
  for_each = local.federated_subjects

  name                = "github-${each.key}"
  resource_group_name = azurerm_resource_group.tfstate.name
  parent_id           = azurerm_user_assigned_identity.github.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = each.value
}

# Contributor: crea y modifica recursos.
resource "azurerm_role_assignment" "github_contributor" {
  scope                = data.azurerm_subscription.current.id
  role_definition_name = "Contributor"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

# RBAC Administrator CON CONDICIÓN: solo puede asignar/quitar los roles de local.delegable_roles.
# Así la identidad de GitHub nunca podrá darse a sí misma (ni a nadie) Owner o Contributor.
resource "azurerm_role_assignment" "github_rbac_admin_constrained" {
  scope                = data.azurerm_subscription.current.id
  role_definition_name = "Role Based Access Control Administrator"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
  condition_version    = "2.0"
  condition            = <<-EOT
    (
      (
        !(ActionMatches{'Microsoft.Authorization/roleAssignments/write'})
      )
      OR
      (
        @Request[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${local.delegable_role_list}}
      )
    )
    AND
    (
      (
        !(ActionMatches{'Microsoft.Authorization/roleAssignments/delete'})
      )
      OR
      (
        @Resource[Microsoft.Authorization/roleAssignments:RoleDefinitionId] ForAnyOfAnyValues:GuidEquals {${local.delegable_role_list}}
      )
    )
  EOT
}

# Lectura/escritura del estado remoto.
resource "azurerm_role_assignment" "github_tfstate" {
  scope                = azurerm_storage_account.tfstate.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.github.principal_id
}

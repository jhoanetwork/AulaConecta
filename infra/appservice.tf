resource "azurerm_service_plan" "main" {
  name                = "asp-${local.name_suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  os_type             = "Linux"
  sku_name            = var.app_service_sku
  tags                = local.tags
}

locals {
  is_free_tier = var.app_service_sku == "F1"
  kv_ref       = "@Microsoft.KeyVault(VaultName=${azurerm_key_vault.main.name};SecretName=%s)"
}

# Una sola Web App: API en /api y el build de React en /.
resource "azurerm_linux_web_app" "main" {
  name                                           = "app-${local.name_suffix}-${random_string.suffix.result}"
  resource_group_name                            = azurerm_resource_group.main.name
  location                                       = azurerm_resource_group.main.location
  service_plan_id                                = azurerm_service_plan.main.id
  https_only                                     = true
  client_affinity_enabled                        = false
  ftp_publish_basic_authentication_enabled       = false
  webdeploy_publish_basic_authentication_enabled = false
  tags                                           = local.tags

  identity {
    type = "SystemAssigned"
  }

  site_config {
    always_on                         = local.is_free_tier ? false : true
    http2_enabled                     = true
    minimum_tls_version               = "1.2"
    scm_minimum_tls_version           = "1.2"
    ftps_state                        = "Disabled"
    health_check_path                 = local.is_free_tier ? null : "/api/health"
    health_check_eviction_time_in_min = local.is_free_tier ? null : 5
    app_command_line                  = "bash startup.sh"

    application_stack {
      python_version = "3.12"
    }
  }

  # GEMINI_API_KEY / ANTHROPIC_API_KEY apuntan a secretos que NO crea Terraform (para no dejar las API keys en
  # el estado): se cargan a mano con `az keyvault secret set --name gemini-api-key` (o anthropic-api-key).
  app_settings = {
    ENVIRONMENT                           = var.environment
    DATABASE_URL                          = format(local.kv_ref, azurerm_key_vault_secret.database_url.name)
    JWT_SECRET                            = format(local.kv_ref, azurerm_key_vault_secret.jwt_secret.name)
    COOKIE_SECURE                         = "true"
    STORAGE_ACCOUNT_URL                   = azurerm_storage_account.files.primary_blob_endpoint
    STORAGE_CONTAINER                     = azurerm_storage_container.attachments.name
    APPLICATIONINSIGHTS_CONNECTION_STRING = azurerm_application_insights.main.connection_string
    SIGNALR_ENABLED                       = tostring(var.enable_signalr)
    SEED_DEMO                             = tostring(var.seed_demo)
    LLM_ENABLED                           = tostring(var.enable_llm)
    LLM_PROVIDER                          = var.llm_provider
    LLM_MODEL                             = var.llm_model
    GEMINI_API_KEY                        = format(local.kv_ref, "gemini-api-key")
    ANTHROPIC_API_KEY                     = format(local.kv_ref, "anthropic-api-key")
    SEED_PASSWORD                         = format(local.kv_ref, azurerm_key_vault_secret.seed_password.name)
    SCM_DO_BUILD_DURING_DEPLOYMENT        = "true"
  }

  logs {
    detailed_error_messages = true
    failed_request_tracing  = true

    http_logs {
      file_system {
        retention_in_days = 7
        retention_in_mb   = 35
      }
    }
  }

  lifecycle {
    # El pipeline de la app gestiona estas claves que agrega Azure al desplegar.
    ignore_changes = [
      app_settings["WEBSITE_RUN_FROM_PACKAGE"],
      tags["hidden-link: /app-insights-resource-id"],
    ]
  }
}

resource "azurerm_monitor_diagnostic_setting" "webapp" {
  name                       = "diag-to-log"
  target_resource_id         = azurerm_linux_web_app.main.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id

  enabled_log {
    category = "AppServiceHTTPLogs"
  }

  enabled_log {
    category = "AppServiceConsoleLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}

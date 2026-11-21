resource "azurerm_resource_group" "main" {
  name     = "rg-${local.name_suffix}"
  location = var.location
  tags     = local.tags
}

# ------------------------------ Observabilidad -------------------------------
resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-${local.name_suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days
  daily_quota_gb      = 1 # tope de ingesta para cuidar el crédito
  tags                = local.tags
}

resource "azurerm_application_insights" "main" {
  name                = "appi-${local.name_suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  workspace_id        = azurerm_log_analytics_workspace.main.id
  application_type    = "web"
  tags                = local.tags
}

# --------------------------------- SignalR -----------------------------------
resource "azurerm_signalr_service" "main" {
  count = var.enable_signalr ? 1 : 0

  name                = "sigr-${local.name_suffix}"
  resource_group_name = azurerm_resource_group.main.name
  location            = azurerm_resource_group.main.location
  service_mode        = "Default"
  tags                = local.tags

  sku {
    name     = "Free_F1"
    capacity = 1
  }
}

# -------------------------------- Presupuesto --------------------------------
data "azurerm_subscription" "current" {}

resource "azurerm_consumption_budget_subscription" "main" {
  count = var.enable_budget ? 1 : 0

  name            = "budget-${local.name_suffix}"
  subscription_id = data.azurerm_subscription.current.id
  amount          = var.monthly_budget_usd
  time_grain      = "Monthly"

  time_period {
    start_date = var.budget_start_date
  }

  dynamic "notification" {
    for_each = toset([50, 80, 100])
    content {
      enabled        = true
      threshold      = notification.value
      operator       = "GreaterThanOrEqualTo"
      threshold_type = "Actual"
      contact_emails = [var.owner_email]
    }
  }

  notification {
    enabled        = true
    threshold      = 100
    operator       = "GreaterThanOrEqualTo"
    threshold_type = "Forecasted"
    contact_emails = [var.owner_email]
  }

  lifecycle {
    ignore_changes = [time_period]
  }
}

output "AZURE_CLIENT_ID" {
  description = "Client ID de la identidad de GitHub (variable del repo AZURE_CLIENT_ID)."
  value       = azurerm_user_assigned_identity.github.client_id
}

output "AZURE_TENANT_ID" {
  value = data.azurerm_client_config.current.tenant_id
}

output "AZURE_SUBSCRIPTION_ID" {
  value = data.azurerm_subscription.current.subscription_id
}

output "TFSTATE_RESOURCE_GROUP" {
  value = azurerm_resource_group.tfstate.name
}

output "TFSTATE_STORAGE_ACCOUNT" {
  value = azurerm_storage_account.tfstate.name
}

output "TFSTATE_CONTAINER" {
  value = azurerm_storage_container.tfstate.name
}

output "gh_commands" {
  description = "Comandos para cargar las variables en GitHub (son identificadores, no secretos)."
  value       = <<-EOT
    gh variable set AZURE_CLIENT_ID --body "${azurerm_user_assigned_identity.github.client_id}"
    gh variable set AZURE_TENANT_ID --body "${data.azurerm_client_config.current.tenant_id}"
    gh variable set AZURE_SUBSCRIPTION_ID --body "${data.azurerm_subscription.current.subscription_id}"
    gh variable set TFSTATE_RESOURCE_GROUP --body "${azurerm_resource_group.tfstate.name}"
    gh variable set TFSTATE_STORAGE_ACCOUNT --body "${azurerm_storage_account.tfstate.name}"
    gh variable set TFSTATE_CONTAINER --body "${azurerm_storage_container.tfstate.name}"
  EOT
}

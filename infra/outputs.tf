output "resource_group_name" {
  value = azurerm_resource_group.main.name
}

output "webapp_name" {
  description = "Nombre de la Web App (variable AZURE_WEBAPP_NAME en GitHub)."
  value       = azurerm_linux_web_app.main.name
}

output "webapp_url" {
  value = "https://${azurerm_linux_web_app.main.default_hostname}"
}

output "postgres_fqdn" {
  value = azurerm_postgresql_flexible_server.main.fqdn
}

output "key_vault_name" {
  value = azurerm_key_vault.main.name
}

output "storage_account_name" {
  value = azurerm_storage_account.files.name
}

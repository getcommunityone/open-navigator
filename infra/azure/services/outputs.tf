output "resource_group_name" { value = azurerm_resource_group.services.name }
output "storage_account_name" { value = azurerm_storage_account.data.name }
output "key_vault_name" { value = azurerm_key_vault.main.name }
output "communication_service_name" { value = azurerm_communication_service.main.name }
output "email_azure_managed_from_domain" { value = azurerm_email_communication_service_domain.azure_managed.mail_from_sender_domain }
output "email_custom_domain_verification_records" {
  description = "DNS records the owner adds at the DNS host for communityone.com."
  value       = azurerm_email_communication_service_domain.custom.verification_records
}
output "container_app_environment_id" { value = azurerm_container_app_environment.main.id }
output "container_registry_login_server" { value = azurerm_container_registry.main.login_server }
output "dev_site_url" {
  description = "The dev copy of the public site (#3843)."
  value       = local.dev_site_url
}
output "email_sender_address" { value = "support@${var.custom_email_domain}" }
output "email_smtp_client_id" { value = azuread_application.email_smtp.client_id }
output "email_smtp_username" {
  description = "SMTP_USER for core_lib.email: [ACS resource].[Entra app client id].[tenant id]."
  value       = "${azurerm_communication_service.main.name}.${azuread_application.email_smtp.client_id}.${data.azurerm_client_config.current.tenant_id}"
}

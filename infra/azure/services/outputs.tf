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
output "dev_site_ship_client_id" {
  description = "Client id of the identity the dev-site ship workflow signs in as (#4177): the nonprod environment's DEV_SITE_SHIP_CLIENT_ID."
  value       = azurerm_user_assigned_identity.dev_site_ship.client_id
}
output "tenant_id" { value = data.azurerm_client_config.current.tenant_id }
output "subscription_id" { value = data.azurerm_client_config.current.subscription_id }
output "email_sender_address" { value = "support@${var.custom_email_domain}" }
output "email_smtp_client_id" { value = azuread_application.email_smtp.client_id }
output "email_smtp_username" {
  description = "SMTP_USER for core_lib.email: [ACS resource].[Entra app client id].[tenant id]."
  value       = "${azurerm_communication_service.main.name}.${azuread_application.email_smtp.client_id}.${data.azurerm_client_config.current.tenant_id}"
}
output "agilenav_url" {
  description = "The admin app's address (#3634); null until agilenav_image is set."
  value       = local.agilenav_count == 1 ? "https://${azurerm_container_app.agilenav[0].ingress[0].fqdn}" : null
}
output "agilenav_auth_client_id" {
  description = "The Entra app to make the admin app's client secret for (#3634); null until agilenav_image is set."
  value       = local.agilenav_count == 1 ? azuread_application.agilenav_auth[0].client_id : null
}
output "discover_sites_container_name" {
  description = "Private Blob container for Discover offload todo/done JSONL batches (#4687)."
  value       = one(azurerm_storage_container.discover_sites[*].name)
}
output "discover_sites_identity_client_id" {
  description = "Client id of the managed identity used by the Discover offload Container Apps Job (#4687)."
  value       = one(azurerm_user_assigned_identity.discover_sites[*].client_id)
}

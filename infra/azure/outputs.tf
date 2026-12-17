output "subscriptions" {
  description = "Created subscriptions keyed by logical name: display name, subscription_id, and tenant."
  value = {
    for key, sub in azurerm_subscription.this : key => {
      name            = sub.subscription_name
      subscription_id = sub.subscription_id
      tenant_id       = sub.tenant_id
      workload        = sub.workload
    }
  }
}

output "subscription_ids" {
  description = "Map of logical name -> subscription GUID, handy for downstream provider aliases."
  value       = { for key, sub in azurerm_subscription.this : key => sub.subscription_id }
}

output "budget" {
  description = "The cost-alert budget, if configured."
  value = length(azurerm_consumption_budget_subscription.this) == 0 ? null : {
    name       = azurerm_consumption_budget_subscription.this[0].name
    amount_usd = azurerm_consumption_budget_subscription.this[0].amount
    thresholds = var.subscription_budget.thresholds
  }
}

output "databricks_workspace_url" {
  description = "Databricks workspace URL, if managed by Terraform."
  value       = length(azurerm_databricks_workspace.this) == 0 ? null : "https://${azurerm_databricks_workspace.this[0].workspace_url}"
}

output "services" {
  description = "The launch services (#3570), from the services module."
  value = {
    resource_group_name                      = module.services.resource_group_name
    storage_account_name                     = module.services.storage_account_name
    key_vault_name                           = module.services.key_vault_name
    communication_service_name               = module.services.communication_service_name
    email_azure_managed_from_domain          = module.services.email_azure_managed_from_domain
    email_custom_domain_verification_records = module.services.email_custom_domain_verification_records
    container_app_environment_id             = module.services.container_app_environment_id
    email_sender_address                     = module.services.email_sender_address
    email_smtp_client_id                     = module.services.email_smtp_client_id
    email_smtp_username                      = module.services.email_smtp_username
    agilenav_url                             = module.services.agilenav_url
    agilenav_auth_client_id                  = module.services.agilenav_auth_client_id
    dev_site_url                             = module.services.dev_site_url
    dev_site_ship_client_id                  = module.services.dev_site_ship_client_id
    tenant_id                                = module.services.tenant_id
    subscription_id                          = module.services.subscription_id
  }
}

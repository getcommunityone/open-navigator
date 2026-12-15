data "azurerm_client_config" "current" {}

# Names follow web_docs/docs/deployment/azure-naming-conventions.md: <type>-<workload>-<env>-<region>-<instance>.
# Storage allows only lowercase letters and digits, and Key Vault at most 24 characters, so those two use the short
# region "eus" (#3613; they used a random suffix before).

resource "azurerm_resource_group" "services" {
  name     = "rg-opennav-services-prod-eastus-001"
  location = var.location
  tags     = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

# ---------------------------------------------------------------- storage: meeting audio and crawl results
resource "azurerm_storage_account" "data" {
  name                            = "stopennavprodeus001"
  resource_group_name             = azurerm_resource_group.services.name
  location                        = var.location
  account_tier                    = "Standard"
  account_replication_type        = "LRS"
  account_kind                    = "StorageV2"
  min_tls_version                 = "TLS1_2"
  allow_nested_items_to_be_public = false
  shared_access_key_enabled       = false
  default_to_oauth_authentication = true
  tags                            = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_storage_container" "meeting_audio" {
  name                  = "meeting-audio"
  storage_account_id    = azurerm_storage_account.data.id
  container_access_type = "private"

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_storage_container" "crawl_results" {
  name                  = "crawl-results"
  storage_account_id    = azurerm_storage_account.data.id
  container_access_type = "private"

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

# Audio is written once and rarely read: Cool from day 1, Cold after 30 days.
resource "azurerm_storage_management_policy" "audio_tiers" {
  storage_account_id = azurerm_storage_account.data.id
  rule {
    name    = "meeting-audio-tiers"
    enabled = true
    filters {
      prefix_match = ["meeting-audio/"]
      blob_types   = ["blockBlob"]
    }
    actions {
      base_blob {
        tier_to_cool_after_days_since_creation_greater_than = 1
        tier_to_cold_after_days_since_creation_greater_than = 30
      }
    }
  }
}

resource "azurerm_role_assignment" "me_blob" {
  scope                = azurerm_storage_account.data.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = data.azurerm_client_config.current.object_id
}

# ---------------------------------------------------------------- Key Vault
resource "azurerm_key_vault" "main" {
  name                       = "kv-opennav-prod-eus-001"
  resource_group_name        = azurerm_resource_group.services.name
  location                   = var.location
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  sku_name                   = "standard"
  rbac_authorization_enabled = true
  soft_delete_retention_days = 7
  purge_protection_enabled   = false
  tags                       = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_role_assignment" "me_secrets" {
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

# ---------------------------------------------------------------- email
resource "azurerm_communication_service" "main" {
  name                = "acs-opennav-prod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  data_location       = "United States"
  tags                = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_email_communication_service" "main" {
  name                = "ecs-opennav-prod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  data_location       = "United States"
  tags                = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

# For testing now: an Azure-managed sending domain (xxxx.azurecomm.net).
resource "azurerm_email_communication_service_domain" "azure_managed" {
  name              = "AzureManagedDomain"
  email_service_id  = azurerm_email_communication_service.main.id
  domain_management = "AzureManaged"
  tags              = var.tags
}

# For launch: our own domain. It works once the owner adds the DNS records in the outputs.
resource "azurerm_email_communication_service_domain" "custom" {
  name              = var.custom_email_domain
  email_service_id  = azurerm_email_communication_service.main.id
  domain_management = "CustomerManaged"
  tags              = var.tags

  # Holds data or a verified domain: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_communication_service_email_domain_association" "azure_managed" {
  communication_service_id = azurerm_communication_service.main.id
  email_service_domain_id  = azurerm_email_communication_service_domain.azure_managed.id
}

# ---------------------------------------------------------------- Container Apps base (crawl jobs come after launch)
resource "azurerm_log_analytics_workspace" "main" {
  name                = "log-opennav-prod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  sku                 = "PerGB2018"
  retention_in_days   = 30
  daily_quota_gb      = 0.5
  tags                = var.tags
}

resource "azurerm_container_app_environment" "main" {
  name                       = "cae-opennav-prod-eastus-001"
  resource_group_name        = azurerm_resource_group.services.name
  location                   = var.location
  log_analytics_workspace_id = azurerm_log_analytics_workspace.main.id
  tags                       = var.tags

  # Azure adds this profile to every new environment; declared so plan shows no change (#3602).
  workload_profile {
    name                  = "Consumption"
    workload_profile_type = "Consumption"
  }
}

# ---------------------------------------------------------------- container images (#3739)
# Private images for the admin app (#3634) and the site (#3630). No admin user: people sign in with `az acr login`, and
# each app pulls with its own managed identity (AcrPull, added with the app), so there is no password to keep or renew.
resource "azurerm_container_registry" "main" {
  name                = "cropennavprodeus001"
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  sku                 = "Basic"
  admin_enabled       = false
  tags                = var.tags
}

# ---------------------------------------------------------------- email from support@communityone.com (#3576)
# Design: web_docs/docs/development/weekly-email-and-alerts-design.md.

data "azuread_client_config" "current" {}

# Presses Verify for communityone.com (Domain, SPF, DKIM, DKIM2) once, when created. It only starts the check, which
# passes once the GoDaddy records in azure-services.md resolve. To run it again, the owner replaces these four.
resource "azapi_resource_action" "verify_custom_domain" {
  for_each    = toset(["Domain", "SPF", "DKIM", "DKIM2"])
  type        = "Microsoft.Communication/emailServices/domains@2023-04-01"
  resource_id = azurerm_email_communication_service_domain.custom.id
  action      = "initiateVerification"
  method      = "POST"
  body        = { verificationType = each.key }
}

# Link communityone.com to the Communication Service and add the sender support@communityone.com, after Verify.
resource "azurerm_communication_service_email_domain_association" "custom" {
  count                    = var.custom_email_domain_verified ? 1 : 0
  communication_service_id = azurerm_communication_service.main.id
  email_service_domain_id  = azurerm_email_communication_service_domain.custom.id
}

resource "azurerm_email_communication_service_domain_sender_username" "support" {
  count                   = var.custom_email_domain_verified ? 1 : 0
  name                    = "support"
  email_service_domain_id = azurerm_email_communication_service_domain.custom.id
  display_name            = "CommunityOne Navigator"
}

# The Entra app SMTP signs in as. Its client secret is made by the owner in the portal and kept in Key Vault and the
# repository secret SMTP_PASSWORD, never in Terraform state.
resource "azuread_application" "email_smtp" {
  display_name = "app-opennav-email-smtp-prod-001"
  owners       = [data.azuread_client_config.current.object_id]
}

resource "azuread_service_principal" "email_smtp" {
  client_id = azuread_application.email_smtp.client_id
  owners    = [data.azuread_client_config.current.object_id]
}

resource "azurerm_role_assignment" "email_smtp" {
  scope                = azurerm_communication_service.main.id
  role_definition_name = "Communication and Email Service Owner"
  principal_id         = azuread_service_principal.email_smtp.object_id
  principal_type       = "ServicePrincipal"
}

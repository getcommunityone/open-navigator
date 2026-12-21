# Discover website-read offload (#4687).
# Private Blob container for todo/done JSONL batches plus an opt-in Container Apps Job that reads
# government websites with no database and no YouTube credentials.
#
# Every resource here waits for var.discover_offload_image: with the default (empty) nothing is planned (#5062).

locals {
  discover_offload_count = var.discover_offload_image == "" ? 0 : 1
}

resource "azurerm_storage_container" "discover_sites" {
  count = local.discover_offload_count

  name                  = "discover-sites"
  storage_account_id    = azurerm_storage_account.data.id
  container_access_type = "private"

  # Holds active batch files: never destroyed or replaced by Terraform (#3627).
  lifecycle {
    prevent_destroy = true
  }
}

resource "azurerm_user_assigned_identity" "discover_sites" {
  count = local.discover_offload_count

  name                = "id-opennav-discover-prod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_role_assignment" "discover_sites_blob" {
  count = local.discover_offload_count

  scope                = azurerm_storage_container.discover_sites[0].resource_manager_id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = azurerm_user_assigned_identity.discover_sites[0].principal_id
}

resource "azurerm_role_assignment" "discover_sites_acr_pull" {
  count = local.discover_offload_count

  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.discover_sites[0].principal_id
}

resource "azurerm_container_app_job" "discover_sites" {
  count                        = local.discover_offload_count
  name                         = "caj-opennav-discover-sites-001"
  resource_group_name          = azurerm_resource_group.services.name
  location                     = var.location
  container_app_environment_id = azurerm_container_app_environment.main.id
  replica_timeout_in_seconds   = 7200
  replica_retry_limit          = 1
  workload_profile_name        = "Consumption"
  tags                         = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.discover_sites[0].id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.discover_sites[0].id
  }

  manual_trigger_config {
    parallelism              = var.discover_offload_parallelism
    replica_completion_count = var.discover_offload_parallelism
  }

  template {
    container {
      name   = "discover-sites-worker"
      image  = "${azurerm_container_registry.main.login_server}/${var.discover_offload_image}"
      cpu    = 0.5
      memory = "1Gi"

      env {
        name  = "AZURE_STORAGE_ACCOUNT"
        value = azurerm_storage_account.data.name
      }
      env {
        name  = "AZURE_STORAGE_CONTAINER"
        value = azurerm_storage_container.discover_sites[0].name
      }
      env {
        name  = "AZURE_CLIENT_ID"
        value = azurerm_user_assigned_identity.discover_sites[0].client_id
      }
      env {
        name  = "SCRAPE_VPN_BYPASS_RETRY"
        value = "false"
      }
      env {
        name  = "OPEN_NAVIGATOR_DIRECT_FALLBACK"
        value = "0"
      }
    }
  }
}

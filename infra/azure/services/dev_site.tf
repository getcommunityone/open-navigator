# ---------------------------------------------------------------- dev copy of the public site (#3843)
# The same image as the live site, on its own Lakebase branch. Idle, it runs nothing. Steps and cost:
# web_docs/docs/development/azure-services.md, "The dev site". Secrets are written to Key Vault by
# `python -m hosting.azure.dev_site prepare`; Terraform only names them, so none reach the state file.

locals {
  dev_site_name = "ca-opennav-nonprod-eastus-001"
  dev_site_url  = "https://${local.dev_site_name}.${azurerm_container_app_environment.main.default_domain}"
  dev_site_tags = merge(var.tags, { env = "nonprod", owner_decision = "2026-12-15", issue = "3843" })

  # Key Vault secret => the environment variable the API reads. The database setting still has Neon's name (#2390).
  dev_site_secrets = {
    "dev-site-database-url"         = "NEON_DATABASE_URL"
    "dev-site-jwt-secret-key"       = "JWT_SECRET_KEY"
    "dev-site-admin-emails"         = "ADMIN_EMAILS"
    "dev-site-google-client-id"     = "GOOGLE_CLIENT_ID"
    "dev-site-google-client-secret" = "GOOGLE_CLIENT_SECRET"
  }

  dev_site_env = {
    # The site's own address: sign-in callbacks, canonical links and allowed origins.
    API_BASE_URL         = local.dev_site_url
    FRONTEND_URL         = local.dev_site_url
    PUBLIC_SITE_URL      = local.dev_site_url
    CORS_ALLOWED_ORIGINS = local.dev_site_url
    SITE_NOINDEX         = "1"
    # It can show jobs and deployments but never start one.
    BATCH_JOBS_ALLOW_LAUNCH  = "0"
    DEPLOYMENTS_ALLOW_LAUNCH = "0"
    SOURCES_ALLOW_LAUNCH     = "0"
  }
}

resource "azurerm_user_assigned_identity" "dev_site" {
  name                = "id-opennav-nonprod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  tags                = local.dev_site_tags
}

resource "azurerm_role_assignment" "dev_site_pull" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.dev_site.principal_id
  principal_type       = "ServicePrincipal"
}

# Read access to each of its own secrets, not to the whole vault.
resource "azurerm_role_assignment" "dev_site_secret" {
  for_each             = local.dev_site_secrets
  scope                = "${azurerm_key_vault.main.id}/secrets/${each.key}"
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.dev_site.principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_container_app" "dev_site" {
  name                         = local.dev_site_name
  resource_group_name          = azurerm_resource_group.services.name
  container_app_environment_id = azurerm_container_app_environment.main.id
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = local.dev_site_tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.dev_site.id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.dev_site.id
  }

  dynamic "secret" {
    for_each = local.dev_site_secrets
    content {
      name                = secret.key
      identity            = azurerm_user_assigned_identity.dev_site.id
      key_vault_secret_id = "${azurerm_key_vault.main.vault_uri}secrets/${secret.key}"
    }
  }

  ingress {
    external_enabled = true
    target_port      = 7860
    transport        = "auto"
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0 # nothing runs, and nothing is billed, while nobody is looking
    max_replicas = 1

    container {
      name   = "site"
      image  = "${azurerm_container_registry.main.login_server}/open-navigator:dev"
      cpu    = 1
      memory = "2Gi"

      dynamic "env" {
        for_each = local.dev_site_secrets
        content {
          name        = env.value
          secret_name = env.key
        }
      }
      dynamic "env" {
        for_each = local.dev_site_env
        content {
          name  = env.key
          value = env.value
        }
      }

      # /api/health never touches the database, so no probe keeps Lakebase awake. nginx answers before the API is up,
      # so this makes visitors wait for the API instead of meeting an error page.
      startup_probe {
        transport               = "HTTP"
        port                    = 7860
        path                    = "/api/health"
        interval_seconds        = 10
        timeout                 = 5
        failure_count_threshold = 30
      }
      readiness_probe {
        transport        = "HTTP"
        port             = 7860
        path             = "/api/health"
        interval_seconds = 15
        timeout          = 5
      }
      liveness_probe {
        transport               = "HTTP"
        port                    = 7860
        path                    = "/api/health"
        interval_seconds        = 30
        timeout                 = 10
        failure_count_threshold = 5
      }
    }
  }

  # A new version goes on with `python -m hosting.azure.dev_site update`, which changes only the image.
  lifecycle {
    ignore_changes = [template[0].container[0].image]
  }

  depends_on = [azurerm_role_assignment.dev_site_pull, azurerm_role_assignment.dev_site_secret]
}

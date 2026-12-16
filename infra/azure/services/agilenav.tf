# ---------------------------------------------------------------- admin app (agile-navigator) behind Microsoft sign-in (#3634)
# The admin app holds private operations records, so only the owner's Microsoft account may reach it: Container Apps
# authentication (Entra ID) sends anyone else to the sign-in page, the Entra app admits only users assigned to it (the
# owner), and the auth config's allowed identities name the owner's object id as well.
#
# The app stays off the internet until the owner also sets `agilenav_public`, after checking that the sign-in is attached.
#
# Nothing here is created until the owner sets `agilenav_image` (for example "agile-navigator:2026-12-15"), so merging
# this file changes nothing in Azure and a plan shows no change. Before setting it, the owner pushes the image to the
# registry and puts two secrets in Key Vault (steps in web_docs/docs/development/azure-services.md):
#   - `agile-database-url`: the app's own login on the `agile_navigator` Lakebase database (owner decision, 2026-12-15);
#   - `agile-auth-client-secret`: a client secret made in the portal for the Entra app below, never in Terraform state.
#
# Owner decision (2026-12-15): nothing runs around the clock. Zero copies when idle, at most one; probes are TCP only,
# because `/api/health` queries the database and would keep it awake; `DB_POOL_MIN=0` holds no idle connection.

locals {
  agilenav_count    = var.agilenav_image == "" ? 0 : 1
  agilenav_port     = 8000 # agile-navigator Dockerfile: EXPOSE 8000
  agilenav_auth_key = "microsoft-provider-authentication-secret"
  # The owner's own user object id. Without it, whoever runs the apply is taken: if that is a service principal
  # (ARM_CLIENT_ID), the principal, not the owner, would be the one let in, and the owner locked out.
  agilenav_owner = var.agilenav_owner_object_id != "" ? var.agilenav_owner_object_id : data.azuread_client_config.current.object_id
}

resource "azurerm_user_assigned_identity" "agilenav" {
  count               = local.agilenav_count
  name                = "id-agilenav-prod-eastus-001"
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  tags                = var.tags
}

# Pull the image with the app's own identity: no registry password (#3739).
resource "azurerm_role_assignment" "agilenav_acr_pull" {
  count                = local.agilenav_count
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.agilenav[0].principal_id
  principal_type       = "ServicePrincipal"
}

# Read Key Vault secrets. Vault scope, so the app can read every secret in the vault (it reads only the two above):
# scoping to the two secrets would need them to exist before the plan, which a first plan can't promise.
resource "azurerm_role_assignment" "agilenav_kv_secrets" {
  count                = local.agilenav_count
  scope                = azurerm_key_vault.main.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.agilenav[0].principal_id
  principal_type       = "ServicePrincipal"
}

# The Entra app the sign-in uses. Only users assigned to it may sign in, and the only one assigned is the owner.
resource "azuread_application" "agilenav_auth" {
  count            = local.agilenav_count
  display_name     = "app-agilenav-auth-prod-001"
  sign_in_audience = "AzureADMyOrg"
  owners           = [data.azuread_client_config.current.object_id]

  web {
    implicit_grant {
      id_token_issuance_enabled = true
    }
  }

  # The callback address is set by azuread_application_redirect_uris below, once the app's address is known.
  lifecycle {
    ignore_changes = [web[0].redirect_uris]
  }
}

resource "azuread_service_principal" "agilenav_auth" {
  count                        = local.agilenav_count
  client_id                    = azuread_application.agilenav_auth[0].client_id
  app_role_assignment_required = true
  owners                       = [data.azuread_client_config.current.object_id]
}

# The owner is the one user let in (`agilenav_owner_object_id`, else whoever runs the apply). Default access role.
resource "azuread_app_role_assignment" "agilenav_owner" {
  count               = local.agilenav_count
  app_role_id         = "00000000-0000-0000-0000-000000000000"
  principal_object_id = local.agilenav_owner
  resource_object_id  = azuread_service_principal.agilenav_auth[0].object_id
}

resource "azurerm_container_app" "agilenav" {
  count                        = local.agilenav_count
  name                         = "ca-agilenav-prod-eastus-001"
  container_app_environment_id = azurerm_container_app_environment.main.id
  resource_group_name          = azurerm_resource_group.services.name
  revision_mode                = "Single"
  workload_profile_name        = "Consumption"
  tags                         = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.agilenav[0].id]
  }

  registry {
    server   = azurerm_container_registry.main.login_server
    identity = azurerm_user_assigned_identity.agilenav[0].id
  }

  secret {
    name                = "database-url"
    key_vault_secret_id = "${azurerm_key_vault.main.vault_uri}secrets/agile-database-url"
    identity            = azurerm_user_assigned_identity.agilenav[0].id
  }

  secret {
    name                = local.agilenav_auth_key
    key_vault_secret_id = "${azurerm_key_vault.main.vault_uri}secrets/agile-auth-client-secret"
    identity            = azurerm_user_assigned_identity.agilenav[0].id
  }

  ingress {
    # Off the internet until the sign-in below exists: the auth config can only be made after the app, so an app that
    # started public would be open to anyone in between, and would stay open if that step failed.
    external_enabled = var.agilenav_public
    target_port      = local.agilenav_port
    transport        = "auto"

    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  template {
    min_replicas = 0
    max_replicas = 1

    container {
      name   = "agile-navigator"
      image  = "${azurerm_container_registry.main.login_server}/${var.agilenav_image}"
      cpu    = 0.5
      memory = "1Gi"

      env {
        name        = "DATABASE_URL"
        secret_name = "database-url"
      }

      env {
        name  = "DB_POOL_MIN"
        value = "0"
      }

      # TCP only: an HTTP probe on /api/health would query the database and keep it awake (owner, 2026-12-15).
      liveness_probe {
        transport = "TCP"
        port      = local.agilenav_port
      }

      readiness_probe {
        transport = "TCP"
        port      = local.agilenav_port
      }
    }
  }

  # The role assignments must exist before the first revision pulls the image and reads the secrets.
  depends_on = [
    azurerm_role_assignment.agilenav_acr_pull,
    azurerm_role_assignment.agilenav_kv_secrets,
  ]
}

resource "azuread_application_redirect_uris" "agilenav_auth" {
  count          = local.agilenav_count
  application_id = azuread_application.agilenav_auth[0].id
  type           = "Web"
  redirect_uris  = ["https://${azurerm_container_app.agilenav[0].ingress[0].fqdn}/.auth/login/aad/callback"]
}

# Container Apps authentication: every request without a signed-in owner goes to the Microsoft sign-in page.
resource "azapi_resource" "agilenav_auth" {
  count     = local.agilenav_count
  type      = "Microsoft.App/containerApps/authConfigs@2024-03-01"
  name      = "current"
  parent_id = azurerm_container_app.agilenav[0].id

  body = {
    properties = {
      platform = {
        enabled = true
      }
      globalValidation = {
        unauthenticatedClientAction = "RedirectToLoginPage"
        redirectToProvider          = "azureactivedirectory"
      }
      identityProviders = {
        azureActiveDirectory = {
          enabled = true
          registration = {
            clientId                = azuread_application.agilenav_auth[0].client_id
            clientSecretSettingName = local.agilenav_auth_key
            openIdIssuer            = "https://login.microsoftonline.com/${data.azurerm_client_config.current.tenant_id}/v2.0"
          }
          validation = {
            allowedAudiences = ["api://${azuread_application.agilenav_auth[0].client_id}"]
            defaultAuthorizationPolicy = {
              allowedPrincipals = {
                identities = [local.agilenav_owner]
              }
            }
          }
        }
      }
    }
  }
}

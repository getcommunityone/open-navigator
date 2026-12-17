# ---------------------------------------------------------------- ship a branch to the dev site from GitHub (#4177)
# `.github/workflows/dev-site-ship.yml` builds a branch's image and puts it on the dev site (dev_site.tf). It signs in as
# the identity below with GitHub's OIDC token: no password or client secret exists anywhere. The identity can push images
# to the registry and change the dev site's container app, and nothing else: not the live site, Key Vault, storage or the
# databases. Only jobs in this repository's GitHub environment `nonprod` can sign in as it.

locals {
  dev_site_ship_name    = "id-opennav-ship-nonprod-eastus-001"
  dev_site_ship_subject = "repo:getcommunityone/open-navigator:environment:nonprod"
}

resource "azurerm_user_assigned_identity" "dev_site_ship" {
  name                = local.dev_site_ship_name
  resource_group_name = azurerm_resource_group.services.name
  location            = var.location
  tags                = merge(local.dev_site_tags, { issue = "4177" })
}

resource "azurerm_federated_identity_credential" "dev_site_ship" {
  name                = "github-open-navigator-nonprod"
  resource_group_name = azurerm_resource_group.services.name
  parent_id           = azurerm_user_assigned_identity.dev_site_ship.id
  issuer              = "https://token.actions.githubusercontent.com"
  subject             = local.dev_site_ship_subject
  audience            = ["api://AzureADTokenExchange"]
}

# Push the built image (AcrPush includes pull, which the workflow uses to copy the map files out of the running image).
resource "azurerm_role_assignment" "dev_site_ship_push" {
  scope                = azurerm_container_registry.main.id
  role_definition_name = "AcrPush"
  principal_id         = azurerm_user_assigned_identity.dev_site_ship.principal_id
  principal_type       = "ServicePrincipal"
}

# Change the dev site's container app, and only that app.
resource "azurerm_role_assignment" "dev_site_ship_app" {
  scope                = azurerm_container_app.dev_site.id
  role_definition_name = "Contributor"
  principal_id         = azurerm_user_assigned_identity.dev_site_ship.principal_id
  principal_type       = "ServicePrincipal"
}

# Updating a container app's image also needs permission to place it in its environment. No built-in role grants only
# that, so this role holds the one action, on the one environment.
resource "azurerm_role_definition" "container_app_environment_join" {
  name        = "Container Apps environment join (open-navigator dev site ship)"
  scope       = azurerm_container_app_environment.main.id
  description = "Place a container app in this Container Apps environment, and nothing else (#4177)."

  permissions {
    actions = ["Microsoft.App/managedEnvironments/join/action"]
  }

  assignable_scopes = [azurerm_container_app_environment.main.id]
}

resource "azurerm_role_assignment" "dev_site_ship_join" {
  scope              = azurerm_container_app_environment.main.id
  role_definition_id = azurerm_role_definition.container_app_environment_join.role_definition_resource_id
  principal_id       = azurerm_user_assigned_identity.dev_site_ship.principal_id
  principal_type     = "ServicePrincipal"
}

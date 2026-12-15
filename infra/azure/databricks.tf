# Optional Azure Databricks workspace + its resource group, gated on the
# databricks_workspace variable. Resources land in the provider's default
# subscription (ARM_SUBSCRIPTION_ID = opennav-prod).
#
# ACTIVE since #3604: the live Premium workspace dbw-opennav-prod-eastus-001 (made in the portal in
# June 2026) is set in subscriptions.auto.tfvars and imported (imports.tf). Its apps and jobs are
# Databricks bundles under apps/*/databricks.yml, deployed by `make deploy-bundles`.

resource "azurerm_resource_group" "databricks" {
  count    = var.databricks_workspace == null ? 0 : 1
  name     = var.databricks_workspace.resource_group_name
  location = var.databricks_workspace.location
  tags     = var.common_tags
}

resource "azurerm_databricks_workspace" "this" {
  count               = var.databricks_workspace == null ? 0 : 1
  name                = var.databricks_workspace.name
  resource_group_name = azurerm_resource_group.databricks[0].name
  location            = var.databricks_workspace.location
  sku                 = var.databricks_workspace.sku

  # Set to the existing managed RG name when importing, else Azure generates one.
  managed_resource_group_name = var.databricks_workspace.managed_resource_group_name

  custom_parameters {
    no_public_ip = var.databricks_workspace.no_public_ip
  }

  tags = var.common_tags
}

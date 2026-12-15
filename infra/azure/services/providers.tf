# Launch services for open-navigator (#3570). A separate root from ../ (which manages subscriptions),
# with its own local state (gitignored; move to a remote backend later, see README).
#
# Auth: the signed-in Azure CLI user (az login). No secrets in any file.
# The subscription comes from the environment: export ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
terraform {
  required_version = ">= 1.9"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy = false
    }
  }
  # The storage account has shared keys turned off, so data-plane calls use Entra ID.
  storage_use_azuread             = true
  resource_provider_registrations = "none"
}

# Launch services for open-navigator (#3570). Since #3604 this folder is a MODULE called from the one
# Terraform root, ../ (infra/azure/services.tf). Don't run terraform here: run it in infra/azure.
# The azurerm provider settings it needs (Entra ID storage calls, Key Vault soft delete) live in ../providers.tf.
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
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.0"
    }
    azapi = {
      source  = "Azure/azapi"
      version = "~> 2.0"
    }
  }
}


# One Terraform root for all Azure infrastructure (#3604): subscriptions and budget, the Databricks
# workspace (databricks.tf) and the launch services (services.tf -> ./services).
#
# Credentials come from the environment: the signed-in Azure CLI user (az login, with
# ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)), or a service principal's
#   ARM_TENANT_ID, ARM_SUBSCRIPTION_ID, ARM_CLIENT_ID, ARM_CLIENT_SECRET
# (or, preferred, OIDC: ARM_USE_OIDC=true with ARM_OIDC_TOKEN/federated creds).
# Older note: the azurerm provider reads ALL credentials from environment variables:
#   ARM_TENANT_ID, ARM_SUBSCRIPTION_ID, ARM_CLIENT_ID, ARM_CLIENT_SECRET
# (or, preferred, OIDC: ARM_USE_OIDC=true with ARM_OIDC_TOKEN/federated creds).
#
# => No secrets are ever written into .tf files or .tfvars.
# Populate them in .env (see .env.example) and `source` it before running.
provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy = false
    }
  }

  # The services storage account has shared keys turned off, so data-plane calls use Entra ID (#3570).
  storage_use_azuread = true

  # Allow the provider to start even if no resource providers are registered
  # on the bootstrap subscription used purely for authentication.
  resource_provider_registrations = "none"
}

# Entra ID (the SMTP app for email, #3576) and Azure API actions (email domain verification).
provider "azuread" {}

provider "azapi" {}

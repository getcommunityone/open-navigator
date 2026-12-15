# Azure launch services (#3570)

Terraform for the services the January launch needs, in their own resource group
`rg-opennav-services-prod-eastus-001`. The parent folder (`../`) manages subscriptions and the budget alert; this
folder is a separate root with its own state.

What it creates, and why: [Azure services](../../../web_docs/docs/development/azure-services.md).

## Run it

```bash
az login                                   # your own account; no keys in files
export ARM_SUBSCRIPTION_ID=$(az account show --query id -o tsv)
cd infra/azure/services
terraform init
terraform plan -out=tfplan
terraform apply tfplan
terraform output
```

State is local (`terraform.tfstate`, gitignored) on the machine that ran the first apply. Keep a copy of it; moving
it to a remote backend (a container in this storage account) is a follow-up.

## Use it

Storage has shared keys turned off. Read and write with your Azure sign-in:

```bash
az storage blob upload --auth-mode login --account-name $(terraform output -raw storage_account_name) \
  -c meeting-audio -n <state>/<jurisdiction>/<meeting>.opus -f meeting.opus
```

Secrets go in Key Vault (`terraform output -raw key_vault_name`), never in this folder.

# Azure launch services (#3570)

Terraform for the services the January launch needs, in their own resource group
`rg-opennav-services-prod-eastus-001`. Since #3604 this folder is a **module** of the one Terraform root,
`infra/azure` (called from `../services.tf`). Don't run Terraform here.

What it creates, and why: [Azure services](../../../web_docs/docs/development/azure-services.md).

## Run it

From the repository root, signed in with `az login`:

```bash
make deploy-infra-plan   # see what would change
make deploy-infra        # apply it
cd infra/azure && terraform output services
```

State is local (`infra/azure/terraform.tfstate`, gitignored) on the machine that ran the first apply. Keep a copy
of it; moving it to a remote backend is a follow-up.

## Use it

Storage has shared keys turned off. Read and write with your Azure sign-in:

```bash
az storage blob upload --auth-mode login --account-name stopennavprodeus001 \
  -c meeting-audio -n <state>/<jurisdiction>/<meeting>.opus -f meeting.opus
```

Secrets go in Key Vault (`kv-opennav-prod-eus-001`), never in this folder.

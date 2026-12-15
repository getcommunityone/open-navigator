---
pr: 3575
issue: 3570
verdict: approve-with-nits
---

# PR #3575 review

Reviewed against `.claude/review-rubric.md`.

- **Issue and branch:** `build/3570-azure-services`, `Closes #3570`. The issue has all four parts and is filed in Jira.
- **Scans:**
  - Secrets: none. Auth is the Azure CLI sign-in. The subscription id comes from the environment. State, `.terraform/` and the lock file are gitignored. The email domain-verification TXT value is public by design: it goes into DNS.
  - Fabricated data, personal data: none. Data changes: none.
- **Correctness:**
  - Storage has shared keys off, so the provider sets `storage_use_azuread`. Containers use `storage_account_id`, which is management-plane in azurerm 4.
  - The lifecycle rule's prefix `meeting-audio/` matches that container.
  - Key Vault uses RBAC, and the operator gets Secrets Officer.
  - Only the Azure-managed email domain is associated with the communication service. Associating `communityone.com` before it is verified would fail, so that is correct for now.
  - The plan touched only the new resource group.
- **Verification:**
  - `terraform validate` passes. Apply gave 16 added.
  - Blob upload, list and delete worked with `--auth-mode login`. No email was sent.
- **Docs:** `web_docs/docs/development/azure-services.md` has frontmatter and a kebab-case name. It covers the resources, costs, DNS records and the crawl decision.

## Nits
- Terraform state is local to one machine. Move it to a blob backend once a second operator or CI applies it (noted in the README).
- New blobs land in Hot for their first day. Uploads could set `--tier Cool` to skip that day.
- The custom domain needs a second `azurerm_communication_service_email_domain_association` once DNS is verified.

No blocking findings.

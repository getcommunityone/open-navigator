---
title: Azure services for launch
description: The Azure storage, email, Key Vault and Container Apps base that Terraform creates for the January 2027 launch, what each costs, and the DNS records email needs.
---

# Azure services for launch

Issue: [#3570](https://github.com/getcommunityone/open-navigator/issues/3570). Terraform:
`infra/azure/services/`. Subscription: `opennav-prod`. Resource group: `rg-opennav-services-prod-eastus-001`
(East US).

## What exists and why

| Service | Name | Why |
| --- | --- | --- |
| Storage account (StorageV2, LRS) | `stopennavproden8vh` | Meeting audio as Opus, and crawl results. |
| Container `meeting-audio` | | Audio of every non-YouTube meeting is uploaded here before the local copy is deleted; YouTube audio is a backup copy made in parallel (owner, 2026-12-14). |
| Container `crawl-results` | | Output of discovery and crawl jobs. |
| Key Vault (standard, RBAC) | `kv-opennav-prod-en8vh` | Secrets for cloud jobs. Nothing secret lives in the repository. |
| Communication Services + Email | `acs-opennav-prod-en8vh`, `ecs-opennav-prod-en8vh` | Sends the weekly place paper and alerts. |
| Log Analytics (30 days, 0.5 GB/day cap) | `log-opennav-prod-en8vh` | Logs for Container Apps. |
| Container Apps environment (Consumption) | `cae-opennav-prod-en8vh` | Base for crawl jobs. No jobs yet. |

Rules the Terraform sets:

- Storage takes no shared keys and no public access. Every read and write uses an Azure sign-in (Entra ID).
- Audio moves to the Cool tier after 1 day and the Cold tier after 30 days. It is written once and rarely read.
- The person who runs Terraform gets Storage Blob Data Contributor and Key Vault Secrets Officer. Cloud jobs will get
  their own managed identities when they are added.
- The subscription budget alert in `infra/azure/budget.tf` already covers these resources. There is no second budget.

## What it costs

Estimates from Azure list prices in East US, December 2026. Everything is billed to the Azure subscription (Real $
unless the subscription's credit covers it).

| Item | Monthly |
| --- | --- |
| Storage: 200,000 meetings at about 7 MB each (about 1.4 TB) in Cold | about $5 |
| Storage: writes and reads | about $1 |
| Key Vault: a few thousand secret reads | under $1 |
| Email: $0.00025 an email; 50,000 a month | about $13 |
| Log Analytics, capped at 0.5 GB a day | up to about $35, usually far less |
| Container Apps environment with no jobs | $0 |

## Email: what the owner adds to DNS

Email sends today from the Azure-managed domain (`…azurecomm.net`), for testing only. To send from
`communityone.com`, add these records at the DNS host for communityone.com, then verify the domain in the Azure
portal (Email Communication Service → Provision domains → communityone.com → Verify).

| Type | Name | Value |
| --- | --- | --- |
| TXT | `@` | `ms-domain-verification=1e154fd3-bb44-4c8b-a15b-32b182ce7520` |
| TXT (SPF) | `@` | add `include:spf.protection.outlook.com` to the existing SPF record; never add a second SPF record |
| CNAME | `selector1-azurecomm-prod-net._domainkey` | `selector1-azurecomm-prod-net._domainkey.azurecomm.net` |
| CNAME | `selector2-azurecomm-prod-net._domainkey` | `selector2-azurecomm-prod-net._domainkey.azurecomm.net` |

Bulk email follows CAN-SPAM (`AGENTS.md`): who it is from, why, a postal address, and a way to opt out.

## Crawls in Azure

Azure IP ranges are often refused by YouTube and some government hosts, and our rules forbid a VPN or proxy to get
past a block. So YouTube work stays on the owner's machine, and only crawls that work from a data center move to
Container Apps jobs. The discovery plan for launch runs locally; jobs are added here only when a crawl proves it works
from Azure.

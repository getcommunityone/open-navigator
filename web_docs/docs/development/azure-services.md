---
title: Azure services for launch
description: The Azure storage, email, Key Vault and Container Apps base that Terraform creates for the January 2027 launch, what each costs, and the DNS records email needs.
---

# Azure services for launch

Issue: [#3570](https://github.com/getcommunityone/open-navigator/issues/3570). Terraform:
`infra/azure/services/`, a module of the one root `infra/azure` since
[#3604](https://github.com/getcommunityone/open-navigator/issues/3604). Subscription: `opennav-prod`. Resource group: `rg-opennav-services-prod-eastus-001`
(East US).

## Deploy everything

One Terraform root, `infra/azure`, holds the budget, the Databricks workspace and these services. From the
repository root, signed in with `az login` (and `databricks auth login -p opennav-prod` for the bundles):

```bash
make deploy-infra-plan   # what Terraform would change
make deploy-all          # Terraform apply, then the Databricks bundles in BUNDLES
```

Details: `infra/azure/README.md`.

## What exists and why

| Service | Name | Why |
| --- | --- | --- |
| Storage account (StorageV2, LRS) | `stopennavprodeus001` | Meeting audio as Opus, and crawl results. |
| Container `meeting-audio` | | Audio of every non-YouTube meeting is uploaded here before the local copy is deleted; YouTube audio is a backup copy made in parallel (owner, 2026-12-14). |
| Container `crawl-results` | | Output of discovery and crawl jobs. |
| Key Vault (standard, RBAC) | `kv-opennav-prod-eus-001` | Secrets for cloud jobs. Nothing secret lives in the repository. |
| Communication Services + Email | `acs-opennav-prod-eastus-001`, `ecs-opennav-prod-eastus-001` | Sends Our Town Weekly and alerts. |
| Log Analytics (30 days, 0.5 GB/day cap) | `log-opennav-prod-eastus-001` | Logs for Container Apps. |
| Container Apps environment (Consumption) | `cae-opennav-prod-eastus-001` | Base for crawl jobs. No jobs yet. |
| Container registry (Basic) | `cropennavprodeus001` | Private images for the dev site (#3843) and, later, the site (#3630) and the admin app (#3634). |
| Container App, dev site | `ca-opennav-nonprod-eastus-001` | A dev copy of the public site ([below](#the-dev-site-3843)). |

Rules the Terraform sets:

- Storage takes no shared keys and no public access. Every read and write uses an Azure sign-in (Entra ID).
- Audio moves to the Cool tier after 1 day and the Cold tier after 30 days. It is written once and rarely read.
- The person who runs Terraform gets Storage Blob Data Contributor and Key Vault Secrets Officer. Cloud jobs will get
  their own managed identities when they are added.
- The subscription budget alert in `infra/azure/budget.tf` already covers these resources. There is no second budget.

## The dev site (#3843)

A copy of the public site to look at a change on the internet before it reaches www.communityone.com (owner,
2026-12-15). The admin app isn't needed in Azure for this: the pipeline admin pages (batch jobs, website lookup,
Facebook meetings, news refresh, read review, meeting kinds) are still part of this site.

| | |
|---|---|
| Address | `terraform output services` in `infra/azure`, `dev_site_url` |
| App | `ca-opennav-nonprod-eastus-001`, the live site's image (`Dockerfile.huggingface`), 1 CPU and 2 GB |
| Idle | No copy runs. The first visit after a quiet spell waits for the app to start. |
| Database | Lakebase branch `dev` of project `opennav-prod`, also asleep after 5 idle minutes. It starts as a copy of `production`, accounts included, and changes to it never reach `production`. |
| Secrets | Five `dev-site-*` secrets in Key Vault. The app's own identity can read those five and nothing else. |
| Search engines | `SITE_NOINDEX=1`: `robots.txt` turns crawlers away and pages carry `X-Robots-Tag: noindex, nofollow`. |
| Jobs | It can't start batch jobs or deployments. |

Anyone with the address can open it. Sign-in and the admin checks work as on the live site.

**Create it or update everything.** Only the owner runs this, from an up-to-date `main` checkout, signed in with
`az login` and `databricks auth login -p opennav-prod`:

```bash
make deploy-dev-site
```

It makes the database branch and the secrets, then shows Terraform's plan and waits for `yes` twice: first for the
registry and the app's identity, then for the app, once its image is there. It is safe to run again, and no step deletes
anything.

**The registry builds the image (#4011).** The owner's machine sends only the source and the map files. The finished
image is 1.9 GB to send, and a push from that machine was cut off partway.

**Send a new version only:** `python -m hosting.azure.dev_site build`, then `python -m hosting.azure.dev_site update` (`ship` is its old name and
still works, #5355). `build` uses the last commit, not
uncommitted work, so nothing private in the checkout can end up in the image.

**Sign-in methods (#4086).** Each provider sends the reader back to `<dev_site_url>/api/auth/callback/<provider>`, so
that address has to be in the provider's app before a sign-in can finish. Today `<dev_site_url>` is
`https://ca-opennav-nonprod-eastus-001.thankfulmeadow-dad96416.eastus.azurecontainerapps.io`. The owner adds it:

| Provider | Return address | Where to add it | Settings the app reads (Key Vault secrets) |
|---|---|---|---|
| Google | `<dev_site_url>/api/auth/callback/google` | Google Cloud console, the site's OAuth client, Authorized redirect URIs (https://console.cloud.google.com/apis/credentials) | `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (`dev-site-google-client-id`, `dev-site-google-client-secret`) |
| Hugging Face | `<dev_site_url>/api/auth/callback/huggingface` | Hugging Face, Settings, Connected Apps, the app's Redirect URLs (https://huggingface.co/settings/connected-applications) | `HUGGINGFACE_CLIENT_ID`, `HUGGINGFACE_CLIENT_SECRET` (`dev-site-huggingface-client-id`, `dev-site-huggingface-client-secret`) |
| Facebook | `<dev_site_url>/api/auth/callback/facebook` | Meta for Developers, the app, Facebook Login, Settings, Valid OAuth Redirect URIs (https://developers.facebook.com/apps) | `FACEBOOK_APP_ID`, `FACEBOOK_APP_SECRET` (`dev-site-facebook-app-id`, `dev-site-facebook-app-secret`) |
| GitHub | `<dev_site_url>/api/auth/callback/github` | GitHub, Settings, Developer settings, OAuth Apps. A GitHub OAuth app holds one callback URL, so the dev site needs its own app (https://github.com/settings/developers) | `GITHUB_CLIENT_ID`, `GITHUB_CLIENT_SECRET` (`dev-site-github-client-id`, `dev-site-github-client-secret`) |

Only Google's secrets are wired today (`COPIED_SECRETS` in `packages/hosting/src/hosting/azure/dev_site.py` and
`dev_site_secrets` in `infra/azure/services/dev_site.tf`; a test checks the two name the same secrets). The other three
are the names to add, in both places, when the owner sets those apps up; `make deploy-dev-site` (owner only) applies it.

**A sign-in screen offers only what the site has set up.** `GET /api/auth/providers` answers
`{"providers": [...]}`: the providers whose client id and secret are both set on that site, in the order Google,
Facebook, GitHub, Hugging Face. Every sign-in screen (the header menu, the admin sign-in, Follow, Claim this profile,
"Is this you?", the feed set-up) drops a button the site can't start, so the dev site shows only Google until the others
are added. Until the answer arrives, or if it fails, the buttons show as before, and a missing one still answers 503
with the reason on click. No setting's value is ever sent, only provider names.

**Know before you share it:**

- The branch keeps `production`'s database password, because Lakebase copies logins to a new branch. Treat the
  `dev-site-database-url` secret like the live one.
- New data reaches the dev site only when someone publishes to the `dev` branch or resets it from `production`.
- Admin pages that read the local warehouse or `data/cache` (Website lookup, for example) may be empty there.

### Update from GitHub (#4177)

The workflow **Update the dev site** (`.github/workflows/dev-site-ship.yml`) does the same build and update
without the owner's computer, so a branch can go on the dev site from a phone or by an agent. Start it from GitHub (Actions, the
workflow, Run workflow, or the GitHub mobile app) with the branch, tag or commit to use. It:

1. builds that commit's image (tags `open-navigator:<9-character commit>` and `open-navigator:dev`), with the census map
   files copied from the image the dev site runs now, because a runner has none (#1189). If that image has none, it warns
   and the maps are gray;
2. puts the image on `ca-opennav-nonprod-eastus-001`;
3. waits until `/api/health` reports `dev-<commit>`, and fails after 15 minutes if it doesn't.

Only one run goes at a time. It never touches the live site.

**How it signs in.** With GitHub's OIDC token, exchanged for the identity `id-opennav-ship-nonprod-eastus-001`
(`infra/azure/services/dev_site_ship.tf`). No password or client secret is stored in GitHub or anywhere else. The
identity can push images to the registry (`AcrPush`), change the dev site's container app (`Contributor` on that app
only) and place it in its environment (a custom role with that one action). It can't reach the live site, Key Vault,
storage or the databases. Its federated credential accepts only jobs in this repository's GitHub environment `nonprod`.

**One-time set-up (owner).**

1. In `infra/azure`, run a plan and read it. It should create exactly: the identity, its federated credential, a custom
   role definition, and three role assignments (registry push, the dev site's app, the environment join). Nothing is
   changed, replaced or destroyed. Then apply.
2. Read the three values: `terraform output -json services`, keys `dev_site_ship_client_id`, `tenant_id` and
   `subscription_id`.
3. In GitHub (Settings, Environments), create the environment `nonprod` and add three **variables** (not secrets; none
   of them is secret): `DEV_SITE_SHIP_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`. Leave the environment
   open to every branch, since trying unmerged branches is the point. Optionally add yourself as a required reviewer,
   so each run waits for your approval (the GitHub mobile app can approve).

A run before the set-up stops at its first step and names the missing variables.

## Reading and writing meeting audio and crawl results (#3633)

Code: `hosting.azure.blob_store`. One setting picks where every writer stores audio and crawl results:

| Setting | Values | Default |
|---|---|---|
| `STORAGE_TARGET` | `azure`, `gdrive` (the owner's Google Drive through rclone, the old path), `local` | `azure` |
| `AZURE_STORAGE_ACCOUNT` | the storage account | `stopennavprodeus001` |
| `STORAGE_LOCAL_ROOT` | the folder for `local` | `data/storage` |
| `STORAGE_GDRIVE_REMOTE` | the rclone remote for `gdrive` | `gdrive` |

Sign-in is Entra ID (`DefaultAzureCredential`): `az login` on the owner's machine, the managed identity in Azure. No
account keys or connection strings. The signed-in identity needs the "Storage Blob Data Contributor" role on the
account.

Paths, the same on every target:

- **Audio:** `meeting-audio/<state>/<jurisdiction_id>/<YYYY-MM-DD>_<title> [<video_id>].opus`.
  `python -m scrapers.youtube.download_meeting_audio` writes there by default. It uploads, checks the stored size,
  and only then deletes the temp copy. On a mismatch it removes the blob and keeps the file. `--storage gdrive` keeps
  the old Google Drive folders, and the older `--target` flag still works and wins when given.
- **Crawl results:** `crawl-results/<job>/<YYYY-MM-DD>/<file>`. Upload any crawl output with
  `python -m hosting.azure.blob_store put --job nightly-crawl logs/crawl_catalog_a_20261215.log` (the size is
  checked; add `--storage local` or `gdrive` to override the setting).

To read one back: `az storage blob download --account-name stopennavprodeus001 --auth-mode login -c meeting-audio
-n <state>/<jurisdiction_id>/<file> -f <local file>`. To list: `az storage blob list --account-name
stopennavprodeus001 --auth-mode login -c crawl-results --prefix nightly-crawl/ -o table`.

## The admin app behind Microsoft sign-in (#3634)

The admin app ([agile-navigator](https://github.com/getcommunityone/agile-navigator)) can run as the Container App
`ca-agilenav-prod-eastus-001`, defined in `infra/azure/services/agilenav.tf`. Nothing is created until the owner sets
`agilenav_image`, so a plan with the default shows no change.

**Who gets in.** Only the owner's Microsoft account. The app has three locks:

- Container Apps authentication (Entra ID) sends every request without a sign-in to the Microsoft sign-in page.
- The Entra app `app-agilenav-auth-prod-001` lets in only users assigned to it, and the only user assigned is the owner
  (`agilenav_owner_object_id`, else the account that runs the apply).
- The auth config's allowed identities also list only the owner's object id.

**What it runs.** The image from `cropennavprodeus001`, pulled with the identity `id-agilenav-prod-eastus-001`
(AcrPull, so no registry password). `DATABASE_URL` comes from the Key Vault secret `agile-database-url` through the
same identity (Key Vault Secrets User). The database is the app's own `agile_navigator` database and login in the
`opennav-prod` Lakebase project (owner, 2026-12-15). Development stays on the local Postgres.

**Nothing runs around the clock (owner, 2026-12-15).**

- Zero copies when idle, at most one.
- TCP probes only: `/api/health` queries the database and would keep it awake.
- `DB_POOL_MIN=0`, so no idle connection is held open.

**Deploy steps (owner).**

1. Build and push the image:
   `az acr login -n cropennavprodeus001`, then in agile-navigator
   `docker build -t cropennavprodeus001.azurecr.io/agile-navigator:<date> .` and `docker push` that tag.
2. Put the database URL in Key Vault:
   `az keyvault secret set --vault-name kv-opennav-prod-eus-001 -n agile-database-url --value '<url>'`.
3. In `infra/azure`, run a plan with `-var agilenav_image=agile-navigator:<date>` and
   `-var agilenav_owner_object_id=$(az ad signed-in-user show --query id -o tsv)` (your own user, so a service principal
   running the apply never becomes the one account let in), and read what it creates: the identity, two
   role assignments, the Entra app, its service principal and owner assignment, the Container App, its callback address
   and its auth config. A first apply creates the Entra app, and the Container App fails until step 4 is done.
   Leave `agilenav_public` at its default, `false`: the app is then reachable only from inside the Container Apps
   environment, so it is never on the internet before its sign-in exists.
4. In the portal, under the Entra app `app-agilenav-auth-prod-001` (the `agilenav_auth_client_id` output), make a client
   secret and store it as `agile-auth-client-secret`. It never goes in Terraform state. Then apply again. If the first
   revision fails to pull the image or read a secret, the new role assignments are still taking effect: wait a few
   minutes and apply again.
5. Check the sign-in is attached: `az containerapp auth show -n ca-agilenav-prod-eastus-001 -g <services resource group>`
   should show `"enabled": true` and `RedirectToLoginPage`. Only then apply again with `-var agilenav_public=true`, which
   opens the app to the internet and updates its callback address.
6. Open the `agilenav_url` output: it should show the Microsoft sign-in page, and a different account should be refused.
   Keep passing `agilenav_public=true` on later applies; leaving it out takes the app off the internet again.

To update the app, push a new tag and apply with the new `agilenav_image`. To stop paying for it, set `agilenav_image`
back to empty and apply: that deletes the Container App, its identity and the Entra app (the Key Vault secrets stay).

## What it costs

Estimates from Azure list prices in East US, December 2026. Everything is billed to the Azure subscription (Real $
unless the subscription's credit covers it).

| Item | Monthly |
| --- | --- |
| Storage: 200,000 meetings at about 21 MB each (about 4.2 TB) in Cold, at 24 kbps mono ([how measured](#audio-size-measured-3898)) | about $15 (about $40 at 64 kbps) |
| Storage: writes and reads | about $1 |
| Key Vault: a few thousand secret reads | under $1 |
| Email: $0.00025 an email; 50,000 a month | about $13 |
| Log Analytics, capped at 0.5 GB a day | up to about $35, usually far less |
| Container Apps environment with no jobs | $0 |
| Container registry, Basic: $0.1666 a day, 10 GB included, then $0.10 per GB a month | about $5 |
| Admin app Container App (0.5 vCPU, 1 GiB), zero copies when idle: a few hours of use a month stays inside the Consumption plan's monthly free grant (180,000 vCPU-seconds) | $0 |
| Building the dev site's image (#4011): the first 6,000 vCPU-seconds a month are free, then $0.0001 each | about $0 |
| Dev site app (#3843): billed only while it runs; light use should fit the monthly free allowance | about $0 |
| Dev site database: $0.111 per CU-hour at 0.5 CU, only while awake | about 6 cents per hour awake |

### Audio size, measured (#3898)

A size test on 2026-12-15 stored two full meetings (7.4 hours together) as Opus in
`meeting-audio/size-test-20261215/`:

- **Size per hour:** 10.9 MB at 24 kbps mono, and 29.4 MB at 64 kbps.
- **Size per meeting:** the downloader's average meeting is 117.8 minutes, from only the 18 videos with a known
  length. That gives about 21 MB a meeting at 24 kbps and about 58 MB at 64 kbps.
- **Bitrate:** the downloader (`scrapers.youtube.download_meeting_audio`) now defaults to 24 kbps mono on every scope,
  the owner's 16-24 kbps range (#2970). `--opus-bitrate` overrides it.
- **First month:** audio sits in the Cool tier for its first 30 days, which costs about four times the Cold figure in
  the table.
- **Uploads:** they go in 1 MB blocks (`hosting.azure.blob_store.UPLOAD_BLOCK_BYTES`). One 46 MB file sent in a
  single request timed out on the owner's line; the same file went up in 72 seconds in 1 MB blocks, at about
  0.6 MB a second.

The table's earlier figure, 7 MB a meeting and about $5 a month, was too low. Re-measure when more videos have a
known length.

### Why Azure's registry and not a free one

The owner chose Azure Container Registry on 2026-12-15
([#3739](https://github.com/getcommunityone/open-navigator/issues/3739)). Docker Hub and GitHub Container Registry can
be free, but:

- The admin app's image has to be private: its repository is private and its documents are copied into the image.
- A private image on Docker Hub or GitHub needs a stored login or token. If it expires, Azure can't download the image.
  With Azure's registry, each app downloads its image with its own managed identity, so there is no password to renew.

The registry has no admin user. To push an image, sign in with `az acr login -n cropennavprodeus001`.

## DNS at GoDaddy: what the owner adds for email

**DNS stays at GoDaddy.** communityone.com is registered at GoDaddy and its DNS is there (nameservers
`ns33.domaincontrol.com` and `ns34.domaincontrol.com`, checked 2026-12-14). Azure needs only a few records added
there. Moving DNS to Cloudflare is **not** needed for Azure; it is an optional later step for bot protection
([Cloudflare in front of the Space](../deployment/cloudflare.md)).

**Azure email ends on September 30, 2028.** Microsoft announced it on September 23, 2026
([guide](https://learn.microsoft.com/en-us/azure/communication-services/acs-retirement-and-breaking-changes-guide)). We
launch on it and move to Resend in early 2027: [Text and email providers](text-and-email-providers-decision.md) (#3766).

Since 2026-12-15 email sends from `support@communityone.com`. The records below made that possible.

### What is there today (2026-12-14)

| Type | Name | Value | Used by |
| --- | --- | --- | --- |
| MX | `@` | `aspmx.l.google.com` and the `alt1`–`alt4` hosts | Google Workspace mail. Don't touch. |
| TXT | `@` | `v=spf1 include:dc-aa8e722993._spfm.communityone.com ~all` | SPF. GoDaddy's include, which itself includes `_spf.google.com` |
| TXT | `@` | `MS=…`, `google-site-verification=…`, `anthropic-domain-verification…` | Earlier verifications. Don't touch. |
| CNAME | `www` | `hf.space` | The site (Hugging Face Space). Don't touch. |
| — | `_dmarc` | none | No DMARC yet |
| — | `google._domainkey` | none | Google Workspace DKIM not turned on yet |

### Records to add or change

| # | Type | Name (GoDaddy "Name") | Value | TTL |
| --- | --- | --- | --- | --- |
| 1 | TXT | `@` | `ms-domain-verification=548d9b14-e21a-4686-9b22-d696178227f6` | 1 hour |
| 2 | TXT (**edit** the existing SPF) | `@` | `v=spf1 include:dc-aa8e722993._spfm.communityone.com include:spf.protection.outlook.com ~all` | 1 hour |
| 3 | CNAME | `selector1-azurecomm-prod-net._domainkey` | `selector1-azurecomm-prod-net._domainkey.azurecomm.net` | 1 hour |
| 4 | CNAME | `selector2-azurecomm-prod-net._domainkey` | `selector2-azurecomm-prod-net._domainkey.azurecomm.net` | 1 hour |
| 5 | TXT | `_dmarc` | `v=DMARC1; p=none; rua=mailto:<a mailbox you read>` | 1 hour |

- **Row 2 edits the record that is there.** A domain may have only one SPF record; a second `v=spf1` record breaks
  SPF for every sender, Google Workspace included. Keep the GoDaddy include and add the Azure one before `~all`.
- **Row 5, DMARC,** starts at `p=none`: it only reports, it never blocks mail. Gmail and Yahoo expect a DMARC record
  from bulk senders. After a few weeks of clean reports, raise it to `p=quarantine`.
- The values in rows 1, 3 and 4 come from Terraform: `terraform output services` in `infra/azure`
  (`email_custom_domain_verification_records`). If the domain is ever re-created, read them again: on 2026-12-14 the
  services were re-created under standard names (#3613) and row 1 changed.

### Click by click in GoDaddy

1. Open https://dcc.godaddy.com/control/dnsmanagement?domainName=communityone.com (sign in if asked).
2. **Add New Record** → Type **TXT**, Name `@`, Value from row 1, TTL 1 hour → **Save**.
3. Find the TXT record whose value starts `v=spf1` → the pencil (**Edit**) → replace the value with row 2 → **Save**.
   If GoDaddy shows an SPF "wizard" instead, choose to edit the record by hand.
4. **Add New Record** → Type **CNAME**, Name from row 3, Value from row 3 → **Save**. Same again for row 4. If GoDaddy
   adds `.communityone.com` to the name itself, enter only the part shown in the table.
5. **Add New Record** → Type **TXT**, Name `_dmarc`, Value from row 5 → **Save**.

### Check it worked (a few minutes to an hour)

```bash
dig +short TXT communityone.com @ns33.domaincontrol.com          # rows 1 and 2; exactly one v=spf1 line
dig +short CNAME selector1-azurecomm-prod-net._domainkey.communityone.com @ns33.domaincontrol.com
dig +short CNAME selector2-azurecomm-prod-net._domainkey.communityone.com @ns33.domaincontrol.com
dig +short TXT _dmarc.communityone.com @ns33.domaincontrol.com
```

### Verify the domain in Azure (automated, #3641)

Terraform presses Verify itself: `azapi_resource_action.verify_custom_domain` starts the check for Domain, SPF, DKIM
and DKIM2 when the owner applies. It passes only once the GoDaddy records above resolve, so add them first.

1. The owner applies the infrastructure (AGENTS.md "Cloud infrastructure": agents plan, the owner applies). That
   starts verification and creates the SMTP app `app-opennav-email-smtp-prod-001`.
2. Check: Azure portal → **Email Communication Service** `ecs-opennav-prod-eastus-001` → **Provision domains** →
   `communityone.com` shows "Verified" for all four. If one failed because DNS wasn't there yet, press **Verify** on it
   in the portal.
3. Set `custom_email_domain_verified = true` (root variable, for example in a `*.auto.tfvars`) and apply again. That
   links the domain to the Communication Service and adds the sender `support@communityone.com` ("CommunityOne
   Navigator"). Azure refuses to link an unverified domain, which is why it waits.
4. The owner makes the password for the SMTP app and stores it in Key Vault as `smtp-password`, with one command. It
   never shows the password:

   ```bash
   P=$(az ad app credential reset --id 2c64f83a-a30a-4bb1-8ac9-a70630cd4b9e --append --display-name smtp --years 1 --query password -o tsv) && az keyvault secret set --vault-name kv-opennav-prod-eus-001 --name smtp-password --value="$P" --query name -o tsv; unset P
   ```

   Done on 2026-12-15, so **this password stops working on 2027-12-15**. Run the command again before then if email is
   still on Azure. The sending jobs also need it as the repository secret `SMTP_PASSWORD`, and `SMTP_USER` is the output
   `services.email_smtp_username`. The secret never goes in Terraform state.

### Google Workspace DKIM (separate, recommended)

Google Workspace mail has no DKIM today. At https://admin.google.com/ac/apps/gmail/authenticateemail,
generate a key for communityone.com, add the TXT record Google shows (name `google._domainkey`) in GoDaddy the same
way, then press **Start authentication** in Google Admin.

### Undo

Each record can be deleted in GoDaddy's DNS page (the bin icon). For the SPF, put the value back to
`v=spf1 include:dc-aa8e722993._spfm.communityone.com ~all`. Mail through Google Workspace keeps working throughout,
because its MX records are not touched.

Bulk email follows CAN-SPAM (`AGENTS.md`): who it is from, why, a postal address, and a way to opt out.

## Send a real test email (owner)

The simplest test is in the browser:

1. In the [Azure portal](https://portal.azure.com), open the Communication Service `acs-opennav-prod-eastus-001`.
2. In the left menu, under **Email**, click **Try Email**.
3. Pick the domain `communityone.com`, not the one ending in `azurecomm.net`.
4. Fill in your own address, a subject and a short body, then click **Send**.
5. Look in your inbox, then in Spam.

The owner did this on 2026-12-15 and the email reached the Gmail inbox. It shows that mail from our domain is
delivered. It does **not** test the stored password: that check runs from where the site runs, before launch (#3766).

**Mail ports are blocked on the owner's machine.** Ports 25 and 587 time out there, most likely because of the VPN, so a
script that sends over SMTP fails with `TimeoutError`. That doesn't mean the email service is broken.

## How to send a test email locally

`core_lib.email` (#3576) sends the weekly email and alerts. With `EMAIL_TRANSPORT` unset it uses the `console`
transport: it logs the subject, the size and the headers, with the address shown as [recipient] and tokens as [token],
and sends nothing. Settings are listed in `.env.example`.

```bash
export EMAIL_POSTAL_ADDRESS="5617 Lakeridge Court, Tuscaloosa, AL 35406"
export EMAIL_TOKEN_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
export PUBLIC_SITE_URL=http://localhost:5173
uv run python - <<'PY'
from core_lib.email import EmailSettings, OutgoingEmail, StopLink, make_token, one_click_url, send, unsubscribe_page_url
s = EmailSettings.from_env()
secret, site = s.require_token_secret(), s.require_public_site_url()
everything = make_token(1, "all", None, secret=secret)
place = make_token(1, "place", "test_place_al", secret=secret)
print(send(OutgoingEmail(
    to="you@example.test", subject="Our Town Weekly for Testville", text="Test", html="<p>Test</p>",
    reason="You follow Testville on CommunityOne Navigator",
    stop_links=(StopLink("Our Town Weekly for Testville", unsubscribe_page_url(site, place)),),
    stop_all_url=unsubscribe_page_url(site, everything), one_click_url=one_click_url(site, everything),
)))
PY
```

To try the unsubscribe page, make a link the same way for your own local account (`unsubscribe_page_url(site,
make_token(your_user_id, "all", None, secret=secret))`) and open it with the API and web app running. A link is a
credential for that account: don't paste it into an issue, a chat or a log.

**A real email** goes only from the owner's machine, to the owner's own address, after the owner steps in the
[Weekly email and alerts](https://github.com/getcommunityone/open-navigator/pull/3618) design (DNS, Verify, the
domain link and sender name `support`, and the SMTP Entra app). Then set `EMAIL_TRANSPORT=smtp`,
`SMTP_USER=acs-opennav-prod-eastus-001.[Entra app client id].[tenant id]` and `SMTP_PASSWORD` to the app's client
secret (kept in Key Vault `kv-opennav-prod-eus-001`), and run the same script with `to` set to your own address. Azure
starts a custom domain at 30 emails a minute and 100 an hour. Agents never send a real email.

## Crawls in Azure

Azure IP ranges are often refused by YouTube and some government hosts, and our rules forbid a VPN or proxy to get
past a block. So YouTube work stays on the owner's machine, and only crawls that work from a data center move to
Container Apps jobs. The discovery plan for launch runs locally; jobs are added here only when a crawl proves it works
from Azure.

---
sidebar_position: 4
---

# Hugging Face Spaces Deployment

Complete guide to deploy CommunityOne Navigator to Hugging Face Spaces with all three applications running together.

## What Gets Deployed

This deployment runs **all three apps** in a single Docker Space:

| Component | Access Path | Description |
|-----------|-------------|-------------|
| **Documentation** | `/docs` | Docusaurus documentation site |
| **Main App** | `/` | React frontend application |
| **API** | `/api` | FastAPI backend server |

All served through nginx reverse proxy on port 7860 (Hugging Face Spaces default).

## Quick Start for Developers

**TL;DR** - Deploy in 3 commands:

```bash
# 1. Set your Hugging Face username in .env
echo "HF_USERNAME=your_username" >> .env

# 2. Run the deployment script (includes testing)
./deploy-huggingface.sh

# 3. Configure your Space
# - Go to https://huggingface.co/spaces/YOUR_USERNAME/www.communityone.com
# - Settings → Resource configuration → Select "CPU Basic"
# - Settings → Variables and secrets → Add your API keys
```

The script will:
1. Yes Test Docusaurus build (catches config errors)
2. Yes Test Docker build locally (validates deployment)
3. Yes Create the Space on Hugging Face
4. Yes Push your code
5. Yes Trigger automatic build (~10-15 minutes)

**Note**: This project uses the **MIT License** (relicensed from Apache 2.0 in November 2026).


## Cost Breakdown

### Required:
- **CPU Basic Hardware**: ~$0.03/hour = ~$22/month
 - 2 vCPU, 16 GB RAM
 - Required to run Docker Spaces

### Optional:
- **Pro Plan**: $9/month
 - Persistent storage (keeps data between restarts)
 - Better performance
 - Private Spaces option
 - Longer timeout limits

**Total Cost**: $22-31/month depending on plan

## Prerequisites

1. **Hugging Face Account**: Sign up at [huggingface.co](https://huggingface.co)
2. **Hugging Face Token**: Create at [Settings → Access Tokens](https://huggingface.co/settings/tokens)
 - Needs `write` permission
3. **API Keys**: Your OpenAI/Anthropic keys for LLM features
4. **Git**: Installed locally

## Step 1: Prepare Your Repository

The deployment files are already created:
```
.huggingface/
 ├── README.md # Space description (shown on HF)
 ├── nginx.conf # Reverse proxy config
 ├── supervisord.conf # Process manager config
 └── start.sh # Startup script
Dockerfile.huggingface # Multi-stage Docker build
```

## Step 2: Create the Hugging Face Space

### Option A: Using the Web UI

1. Go to [huggingface.co/new-space](https://huggingface.co/new-space)
2. Configure:
 - **Space name**: `open-navigator-for-engagement`
 - **License**: `MIT`
 - **Space SDK**: Select `Docker`
 - **Visibility**: Public or Private
3. Click **Create Space**

### Option B: Using the CLI

```bash
# Install huggingface-hub
pip install huggingface-hub

# Login with your token (`hf auth whoami` checks the current session)
hf auth login

# Create the Space (replace your_hf_username)
hf repos create your_hf_username/open-navigator-for-engagement --repo-type space --space-sdk docker
```

The CLI is `hf`. The older `huggingface-cli` program and the `hf repo` command group were removed in
huggingface_hub 2.x; `hf repos create` works on 1.x and 2.x (#1118). The deployment script below runs the same
command with `--exist-ok`.

## Step 3: Deploy Your Code

### Option A: Automated Deployment (Recommended)

Use the deployment script for easy one-command deployment:

**Step 1: Set your username**

Add to your `.env` file:
```bash
echo "HF_USERNAME=your_hf_username" >> .env
```

Or export for current session:
```bash
export HF_USERNAME=getcommunityone # Replace with your username
```

**Step 2: Run deployment script**
```bash
./deploy-huggingface.sh
```

The script automatically:
- Creates the Space on Hugging Face
- Sets up deployment branch
- Configures Dockerfile and README
- Pushes to Hugging Face

You can also pass username as argument: `./deploy-huggingface.sh YOUR_USERNAME`

**Deploy a release tag, or roll back to one (#3594).** By default the script deploys `main`. Pass `--ref` to build the
Space from a tag instead:

```bash
./deploy-huggingface.sh --ref v1.0.0        # deploy the release
./deploy-huggingface.sh --ref v1.0.0-rc.1   # a practice deploy of a release candidate
```

Rolling back is the same command with the previous tag. Every deploy writes the version into the Space's Dockerfile:
`APP_VERSION` is `git describe --tags --always <ref>` (`v1.0.0` on a tag, `v1.0.0-12-gabc1234` off one) and
`APP_COMMIT` is the short sha. The API reports both on `GET /api/version`, and the site footer links a release tag to
its GitHub Release. The deployment orchestrator takes the same flag:
`python -m hosting.deploy.run_deployment --job-id <id> --steps web --ref v1.0.0`. The whole process is in
[Release process](../development/release-process.md).

### Option B: Manual Deployment

If you prefer manual control:

```bash
# Add Hugging Face as a remote
git remote add hf https://huggingface.co/spaces/YOUR_USERNAME/open-navigator-for-engagement

# Create a deployment branch with the right Dockerfile
git checkout -b huggingface-deploy

# Rename Dockerfile.huggingface to Dockerfile (HF looks for this)
cp Dockerfile.huggingface Dockerfile

# Copy the HF README to root (HF displays this)
cp .huggingface/README.md README_HF.md

# Commit changes
git add Dockerfile README_HF.md .huggingface/
git commit -m "Configure Hugging Face Space deployment"

# Push to Hugging Face
git push hf huggingface-deploy:main
```

## Step 4: Configure Space Settings

1. Go to your Space: `https://huggingface.co/spaces/YOUR_USERNAME/open-navigator-for-engagement`
2. Click **Settings**
3. Under **Resource configuration**:
 - Select **CPU Basic** (minimum required)
 - Or **CPU Upgrade** for better performance
4. Under **Variables and secrets** (Warning IMPORTANT):
 - Add your API keys as secrets:
 ```
 OPENAI_API_KEY = sk-your-key-here
 ANTHROPIC_API_KEY = sk-ant-your-key-here
 HF_TOKEN = hf_your-token-here
 ```
 - Set environment variables:
 ```
 LOG_LEVEL = INFO
 PYTHONUNBUFFERED = 1
 ```
5. Click **Save**

The meeting chat needs `ANTHROPIC_API_KEY` as a secret (or, with `CHAT_PROVIDER=gemini`, a Gemini key). Without it the
chat answers "Chat is not set up on this site yet." To check a running Space, open `/api/chat/status`: it returns the
provider, the model and `"configured": true` or `false`, and never a key.

## Step 5: Wait for Build

The Space will automatically build when you push. This takes **10-15 minutes**:

1. Building documentation (Docusaurus)
2. Building frontend (React + Vite)
3. Installing Python dependencies
4. Configuring nginx reverse proxy
5. Starting services

Watch build progress in the **Logs** tab.

## Yes Step 6: Verify Deployment

Once built, test each component:

### 1. Check Main App
```
https://YOUR_USERNAME-open-navigator-for-engagement.hf.space/
```
Should show the React dashboard.

### 2. Check Documentation
```
https://YOUR_USERNAME-open-navigator-for-engagement.hf.space/docs
```
Should show Docusaurus docs.

### 3. Check API
```
https://YOUR_USERNAME-open-navigator-for-engagement.hf.space/api/docs
```
Should show FastAPI Swagger docs.

### 4. Test API Endpoint
```bash
curl https://YOUR_USERNAME-open-navigator-for-engagement.hf.space/api/health
```
Should return `{"status": "healthy", "timestamp": "...", "version": "v1.0.0"}`.

### 5. Check the version
```bash
curl https://www.communityone.com/api/version
```
Should return the tag you deployed: `{"version": "v1.0.0", "commit": "abc1234", "data_version": "..."}`. A build that
wasn't made by the deploy script reports `"version": "dev"`.

## Updating Your Space

When you make changes to your code:

```bash
# Make your changes in your main branch
git checkout main
# ... make edits ...
git commit -am "Update feature X"

# Merge to deployment branch
git checkout huggingface-deploy
git merge main

# Update Dockerfile if needed
cp Dockerfile.huggingface Dockerfile
git add Dockerfile
git commit -m "Update deployment"

# Push to Hugging Face
git push hf huggingface-deploy:main
```

The Space will automatically rebuild.

## Census map data comes from the deploying checkout

The census maps read static JSON at `/data/census-map/*` (plus ZCTA tiles). That data
is **generated, not stored in git**: `web_app/public/data` falls under the `data/` gitignore rule. The deploy script
force-adds it from the checkout you deploy from, except `jurisdiction_mapping_quality.json`, which is for admins only
(#4146).

- The deploy runs in an isolated clone, and the script hard-links `web_app/public/data` into it (#948). Before that fix,
  the clone had no map data, and the 24 Nov 2026 deploy shipped gray maps ("No map data available … manifest.json could
  not be read").
- If `web_app/public/data/census-map/manifest.json` is missing, the deploy **stops** with an error. Generate the data
  first with `python -m ingestion.census.export_census_map_static --all-years`. To deploy without maps on purpose, set
  `HF_DEPLOY_ALLOW_NO_MAP_DATA=1`.
- The script publishes your **local** `main`, so run `git fetch origin main:main` (or pull) first, or the deploy ships an
  older commit.
- To check after a deploy: `curl -sI https://www.communityone.com/data/census-map/manifest.json` should report
  `content-type: application/json`, not `text/html`.

## Production deploys run locally (#1189)

The GitHub workflow "Deploy to Hugging Face Spaces" (`.github/workflows/deploy-huggingface.yml`) cannot deploy the
census maps. The map JSON is exported from `data/cache` parquet, and a GitHub runner has neither, so a run there stops
with "manifest.json is missing in the deploying checkout" (run 45920806160, 27 Nov 2026).

- **Deploy production from the owner's machine**, after generating the map data:
  `python -m ingestion.census.export_census_map_static --all-years`, then
  `./packages/hosting/scripts/huggingface/deploy-huggingface.sh`.
- The workflow no longer runs on a push to the `deploy` branch. A manual run stops at its first job unless
  **deploy_without_maps** is ticked, which ships every census map gray on purpose (it sets
  `HF_DEPLOY_ALLOW_NO_MAP_DATA=1`).
- The Space is created with `hf repos create … --repo-type space --space-sdk docker --exist-ok` (#1118); the old
  `hf repo create` command no longer exists in huggingface_hub.

## Seeing a new deploy on a phone that visited before

The web app installs a service worker, which serves the site from the device's cache and swaps in a new version when
it finds a new `sw.js`. The Space's nginx sends the service worker files (`sw.js`, `registerSW.js`, `workbox-*.js`,
`manifest.webmanifest`) with `Cache-Control: no-cache, no-store, must-revalidate`, so a device checks for a new
version on every visit. That rule sits inside `location /` in `.huggingface/nginx.conf`, ahead of the rule
for other static files; nginx tries a location's nested rules first, so placed anywhere else it never applies to `sw.js`.

The swap takes two visits: the first loads the old cached page and downloads the new version in the background, and
the next load shows it. So after a deploy, open the site, close the tab, and open it again. If a device is still on
an old version, clear the site's data in the browser's settings.

## The nginx response cache

Crawlers and repeat visitors would otherwise wake the database (Lakebase) on every page, so the Space's nginx keeps
public answers on disk (#3541). The cache zone is `api`, at `/tmp/nginx_cache` (1 GB at most; an entry nobody asks for
in 7 days is dropped). It is set up in `.huggingface/nginx.conf`.

| What | Kept for | Key |
|------|----------|-----|
| Page shells (`@spa`, the HTML with each page's title and meta from `/api/spa-shell`) | 24 h (a 404, 10 min); only a bare path or `?state=XX` | the page's own path and query (`$request_uri`) |
| Sitemaps (`/sitemap*.xml`) | 24 h (a 404, 10 min) | path and query |
| `/api/` answers | as long as the API's `s-maxage` says, and at most 5 minutes more (`stale-while-revalidate=300`) | path and query |

- **Only public answers.** nginx never stores a request that sends `Authorization` (it goes straight to the API), a
  response that sets a cookie, or an `/api/` answer without a `Cache-Control` max-age or `s-maxage`. Under `/api/`, only
  the routes in the API's response-cache allowlist (`ResponseCacheMiddleware` in `api/main.py`) send `s-maxage`, so
  nothing else is stored. A stance pack's `/results` and `/choice-results` are never stored, though the allowlist covers
  them: they carry the reader's own answers.
- **No page with a query string, except `?state=XX`.** A page shell is written to disk only for a bare path or the
  sitemap's story-state pages (`/stories/<slug>?state=XX`); any other query is passed straight to the API (`BYPASS`).
  The sign-in redirect lands on `/<page>?token=<JWT>&auth=login`, a search page carries what the visitor typed
  (`?q=`), and the shell repeats its query in the `seo-rendered` meta, so neither may sit in `/tmp/nginx_cache`. The
  rule is the `$spa_query_no_store` map in `.huggingface/nginx.conf`.
- **A fallback answer is kept a minute, not a day.** When the warehouse doesn't answer in time, a detail or story page
  shell goes out with the default meta, and a sitemap goes out without its detail sections or live stories. The API
  marks those answers `X-Accel-Expires: 60` (`DEGRADED_PROXY_TTL` in `api/routes/seo.py`); nginx honours it over its
  24 h rule and doesn't pass it on, so the next request a minute later fetches the real one.
- **Browsers still get a fresh shell.** nginx ignores the API's `no-store` for its own copy but sends every page shell
  to browsers as `Cache-Control: no-cache, no-store, must-revalidate`, because it names the current deploy's hashed
  bundles. Sitemaps keep the API's `max-age=3600` for crawlers.
- **One refill at a time.** `proxy_cache_lock` sends one request per key to the API while the rest wait, and when an
  entry expires the old copy is served while one request refreshes it. If the API answers 5xx or times out, the old
  copy is served. For page shells and sitemaps the old copy may be of any age. For `/api/` answers it may be at most 5
  minutes past its `s-maxage` (#5947): after that a reader waits for the new answer, or sees the error, so a meeting
  corrected or hidden days ago is never shown from an old copy. Inside the API, `seo_detail._cached` does the same for the sitemap queries: concurrent misses run one
  query under a per-key lock.
- **Seeing it work.** Every proxied answer carries `X-Cache-Status`: `MISS` (fetched and stored), `HIT`, `BYPASS`
  (signed in, or never stored), `EXPIRED`, `STALE` or `UPDATING`. For example
  `curl -sI https://www.communityone.com/meetings/123 | grep -i x-cache-status` shows `MISS`, then `HIT` on the second
  call.

### Clearing the cache

A deploy or a Space restart (Settings → Restart, or a factory rebuild) starts a new container with an empty `/tmp`, so
the cache is always empty after one. That matters: a page shell from the old deploy would point at bundles that no
longer exist.

To clear it without a restart, from a shell in the container:

```bash
rm -rf /tmp/nginx_cache/*
```

nginx keeps running: an entry whose file is gone counts as a miss and is fetched again. Remove the files, not the
folder; nginx creates `/tmp/nginx_cache` only when it starts or reloads, so if the folder itself is gone, run
`nginx -s reload`. Until a publish step purges it, an answer stays up to
24 h after a data rebuild (page shells and sitemaps) or for its `s-maxage` and 5 minutes more (`/api/`).

### Crawlers

`web_app/public/robots.txt` keeps the site open to search engines (Googlebot, Bingbot and the rest; `/api/`, `/auth/`,
`/profile` and `/settings` stay disallowed) and asks SEO tools and AI crawlers to stay out entirely: AhrefsBot,
SemrushBot, MJ12bot, DotBot, GPTBot, CCBot, Bytespider, ClaudeBot, PerplexityBot, Amazonbot, PetalBot, DataForSeoBot
and BLEXBot. robots.txt is a request, not a block; a crawler that ignores it is still answered from the cache where it
can be, and the rate limits and IP blocklist still apply.

## Files stored in Git LFS (PDFs, logos, images)

The deploy drops raw binary files and keeps Git LFS pointers, so a served binary (the strategic plan PDF, the logo
images) has to be in LFS to reach the Space at all. The Space then builds its image from a context that still holds
those files as pointers, so the web build would serve the 130-byte pointer text.

At container start, `.huggingface/restore_lfs_static.sh` fixes that. For every served file that is still a pointer, it
finds the repository file with the same object id, downloads it from the Space's own repository
(`https://huggingface.co/spaces/$SPACE_ID/resolve/main/<path>`), and puts it in place only when its SHA-256 equals the
pointer's `oid`. It runs beside the services, so it does not delay the start, and it never fails the start. Its output
is in `/app/logs/restore_lfs_static.log`, ending with a line such as `restored 12 file(s), 0 not restored`.

- `SPACE_ID` is set by Hugging Face. Without it the script does nothing.
- A private Space needs an `HF_TOKEN` secret with read access, which the script sends as a bearer token.
- A file that is still a pointer after a deploy is named in that log with the reason.

To check after a deploy: `/pdf/c1_strategic_plan.pdf` should download a PDF, not a three-line text file.

## Troubleshooting

### Build Fails

**Check logs**: Click **Logs** tab in your Space

**Common issues**:
- Missing dependencies → Check `requirements.txt`
- Node.js build errors → Check `package.json` versions
- Out of memory → Upgrade to larger hardware

### App Doesn't Start

1. Check environment variables are set
2. Verify API keys are correct
3. Check logs for Python errors
4. Ensure port 7860 is exposed

### 404 Errors

- `/` works but `/docs` doesn't → Check nginx.conf routing
- `/api` returns 404 → Check FastAPI is running on port 8000
- Static files not loading → Check build output directories

### Performance Issues

- **Slow response**: Upgrade to CPU Upgrade or GPU
- **Timeouts**: Enable Pro plan for longer limits
- **Out of memory**: Reduce concurrent workers or upgrade hardware

## Monitoring

### View Logs
```
Settings → Logs → Container logs
```

### Check Resource Usage
```
Settings → Resource configuration → Usage metrics
```

### Monitor API Calls
FastAPI automatically logs requests to `/var/log/supervisor/api.log`

## Security Best Practices

### Secrets Management
Yes DO:
- Add API keys in Space Settings → Variables and secrets
- Use `Secrets` (encrypted), not `Variables` for sensitive data
- Set secrets as "Private" in settings

No DON'T:
- Commit `.env` files with real keys
- Hardcode secrets in code
- Share your Space's API keys

### Access Control
- Set Space to **Private** if using sensitive data
- Use Hugging Face OAuth for user authentication
- Enable rate limiting in FastAPI

## Optimization Tips

### Reduce Build Time
1. Use smaller Docker base images
2. Cache npm dependencies
3. Use multi-stage builds (already configured)

### Improve Performance
1. Enable gzip compression (already configured in nginx)
2. Set cache headers for static assets (already configured)
3. Use CDN for large static files

### Save Costs
1. Use **CPU Basic** instead of GPU (unless you need it)
2. Set **Sleep timeout** for inactive Spaces
3. Use **Persistent storage** only if needed (requires Pro)

## Advanced: Custom Domain

Hugging Face Spaces supports custom domains:

1. Go to Space Settings
2. Under **Custom domain**
3. Add your domain (e.g., `opennavigator.org`)
4. Configure DNS:
 ```
 CNAME record: opennavigator.org → YOUR_USERNAME-open-navigator-for-engagement.hf.space
 ```

## Additional Resources

- [Hugging Face Spaces Documentation](https://huggingface.co/docs/hub/spaces)
- [Docker Spaces Guide](https://huggingface.co/docs/hub/spaces-sdks-docker)
- [Space Configuration](https://huggingface.co/docs/hub/spaces-config-reference)

## 🆘 Getting Help

- **Hugging Face Discord**: [hf.co/join/discord](https://hf.co/join/discord)
- **GitHub Issues**: [Your repo issues](https://github.com/getcommunityone/open-navigator-for-engagement/issues)
- **Space Discussions**: Comment on your Space page

---

## Next Steps

After deployment:
1. Yes Test all three apps thoroughly
2. Yes Share your Space URL with users
3. Yes Monitor usage and costs
4. Yes Set up persistent storage if needed (Pro plan)
5. Yes Configure custom domain (optional)

**Your Space URL**:
```
https://huggingface.co/spaces/YOUR_USERNAME/open-navigator-for-engagement
```

Enjoy your fully deployed civic engagement platform!

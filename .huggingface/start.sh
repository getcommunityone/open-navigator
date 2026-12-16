#!/bin/bash
set -e

echo "🚀 Starting CommunityOne on Hugging Face Spaces..."
echo "📊 Three services architecture:"
echo "  1. Documentation (Docusaurus) - Port 3000"
echo "  2. Main Application (React + Vite) - Port 5173"
echo "  3. API Backend (FastAPI) - Port 8000"
echo "  4. Nginx Reverse Proxy - Port 7860 (HF Spaces public port)"
echo ""

# DEBUG: Check environment variable
echo "🔍 Environment Check:"
echo "   HF_SPACES = ${HF_SPACES:-NOT SET}"
if [ "$HF_SPACES" = "1" ]; then
    echo "   ✅ HF_SPACES is correctly set to 1"
else
    echo "   ❌ WARNING: HF_SPACES is not set to 1"
    echo "   Setting HF_SPACES=1 now..."
    export HF_SPACES=1
fi
echo ""

# Create required directories
mkdir -p /app/logs /app/data /var/log/supervisor

# Verify static files exist
echo "📁 Verifying static files..."
if [ -d "/app/static/docs" ]; then
    echo "✅ Documentation static files found"
    ls -lh /app/static/docs/ | head -5
else
    echo "❌ ERROR: Documentation static files missing at /app/static/docs"
    exit 1
fi

if [ -d "/app/static/frontend" ]; then
    echo "✅ Frontend static files found"
    ls -lh /app/static/frontend/ | head -5
else
    echo "❌ ERROR: Frontend static files missing at /app/static/frontend"
    exit 1
fi

# Install serve for static file hosting (if not already installed)
if ! command -v serve &> /dev/null; then
    echo "📦 Installing serve for static file hosting..."
    npm install -g serve
fi

# IP blocklist for nginx: turn the plain list (one IP/CIDR per line) into geo entries (#rate-limits).
BLOCKLIST_SRC="${API_IP_BLOCKLIST_FILE:-/app/.huggingface/ip-blocklist.txt}"
if [ -f "$BLOCKLIST_SRC" ]; then
    sed -e 's/#.*//' -e 's/[[:space:]]//g' "$BLOCKLIST_SRC" | grep -v '^$' | sed 's/$/ 1;/' > /etc/nginx/ip-blocklist.conf
else
    : > /etc/nginx/ip-blocklist.conf
fi
echo "🚫 nginx blocklist: $(wc -l < /etc/nginx/ip-blocklist.conf) entries"

# A dev copy of the site stays out of search engines (#3843): robots.txt turns every crawler away, and every block that
# sets headers also sends X-Robots-Tag (a block's own add_header replaces the server's). The live site sets nothing.
if [ "${SITE_NOINDEX:-}" = "1" ]; then
    printf 'User-agent: *\nDisallow: /\n' > "${SITE_STATIC_ROOT:-/app/static/frontend}/robots.txt"
    NGINX_CONF="${NGINX_CONF:-/etc/nginx/nginx.conf}"
    if ! grep -q X-Robots-Tag "$NGINX_CONF"; then
        NOINDEX_CONF=$(awk '
            /[{}]/ { done = 0 }
            /^[[:space:]]*add_header / && !done { print "            add_header X-Robots-Tag \"noindex, nofollow\" always;"; done = 1 }
            { print }' "$NGINX_CONF")
        printf '%s\n' "$NOINDEX_CONF" > "$NGINX_CONF"
    fi
    echo "🙈 SITE_NOINDEX=1: search engines are told not to index this copy"
fi

# Test nginx configuration
echo "🔧 Testing nginx configuration..."
nginx -t

# The auth tables are created once, by the API's own startup hook (api/main.py init_database), before uvicorn serves.
# A second init_db here opened another connection and woke the database on every boot (#3539).

# Served files that are still Git LFS pointers are swapped for the real files (#911). This runs
# beside the services so it never delays or fails the start.
if [ -x /app/restore_lfs_static.sh ]; then
    /app/restore_lfs_static.sh /app /app/static/frontend /app/static/docs /app/api/static > /app/logs/restore_lfs_static.log 2>&1 &
fi

# Start all services with supervisor
echo "🎬 Starting all services with supervisor..."
exec /usr/bin/supervisord -c /etc/supervisor/conf.d/supervisord.conf

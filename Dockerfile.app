FROM python:3.11-slim

# Install Node.js for frontend build
RUN apt-get update && apt-get install -y \
    curl \
    tesseract-ocr \
    && curl -fsSL https://deb.nodesource.com/setup_20.x | bash - \
    && apt-get install -y nodejs \
    && apt-get clean \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Copy requirements and install Python dependencies
COPY requirements-cpu.txt .
RUN pip install --no-cache-dir -r requirements-cpu.txt

# The product version (#3594, #3597, web_docs/docs/development/release-process.md). Pass the deployed tag's
# `git describe --tags --always` and short sha as build args; a build without them reports "dev" and no commit.
#   docker build -f Dockerfile.app --build-arg APP_VERSION="$(git describe --tags --always)" \
#     --build-arg APP_COMMIT="$(git rev-parse --short HEAD)" .
ARG APP_VERSION=dev
ARG APP_COMMIT=
ENV APP_VERSION=${APP_VERSION} \
    APP_COMMIT=${APP_COMMIT} \
    VITE_APP_VERSION=${APP_VERSION} \
    VITE_APP_COMMIT=${APP_COMMIT}

# Copy frontend and build
COPY web_app/ ./web_app/
WORKDIR /app/web_app
RUN npm install && npm run build

# Copy backend
WORKDIR /app
COPY api/ ./api/
COPY packages/agents/agents/ ./agents/
COPY packages/core/config/ ./config/
# scrapers.* is imported by api (scrapers.irs.nonprofit_discovery) and pipeline
# (scrapers.irs / scrapers.openstates); flatten its src to a top-level package.
COPY packages/scrapers/src/scrapers/ ./scrapers/
COPY pipeline/ ./pipeline/
COPY visualization/ ./visualization/
COPY databricks/ ./databricks/
COPY .env.example .env

# Expose port
EXPOSE 8000

# Run app
CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]

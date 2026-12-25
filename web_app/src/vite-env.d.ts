/// <reference types="vite/client" />

interface ImportMetaEnv {
  readonly VITE_APP_TITLE: string
  /** The release tag the deploy baked in (`v1.0.0`), or a describe string; unset locally (#3594). */
  readonly VITE_APP_VERSION?: string
  /** Short commit sha of the build (#3594). */
  readonly VITE_APP_COMMIT?: string
  /** Topic sites to turn on (#5254): a comma list of topic slugs, or `all`. Unset: none. See src/topicSites/topicSites.ts. */
  readonly VITE_TOPIC_SITES?: string
  /** The hosted MCP address (#2307). Unset: the "Add to your AI assistant" action is hidden. */
  readonly VITE_MCP_URL?: string
  // OpenTelemetry: OTLP/HTTP traces collector endpoint. When unset, the browser
  // tracer registers NO exporter (no network POSTs) — see src/instrumentation.ts.
  readonly VITE_OTEL_EXPORTER_OTLP_TRACES_ENDPOINT?: string
  readonly VITE_OTEL_EXPORTER_OTLP_ENDPOINT?: string
  // more env variables...
}

interface ImportMeta {
  readonly env: ImportMetaEnv
}

import { defineConfig } from 'vitest/config'
import react from '@vitejs/plugin-react'
import { VitePWA } from 'vite-plugin-pwa'
import fs from 'fs'
import path from 'path'
import { adminOnlyData } from './adminOnlyData'
import { isLeafletWithoutWindow } from './leafletAfterTests'
import { pdfCmaps } from './pdfCmaps'
import { previewCacheDir } from './previewCache'

/** Local writable @assistant-ui tree when root-owned node_modules blocks npm (#630). */
const auiVendor = path.resolve(__dirname, 'vendor/aui-nm/node_modules/@assistant-ui/react')
const auiAliases = fs.existsSync(auiVendor)
  ? {
      '@assistant-ui/react': path.resolve(
        __dirname,
        'vendor/aui-nm/node_modules/@assistant-ui/react',
      ),
      '@assistant-ui/core': path.resolve(
        __dirname,
        'vendor/aui-nm/node_modules/@assistant-ui/core',
      ),
      '@assistant-ui/store': path.resolve(
        __dirname,
        'vendor/aui-nm/node_modules/@assistant-ui/store',
      ),
      '@assistant-ui/tap': path.resolve(
        __dirname,
        'vendor/aui-nm/node_modules/@assistant-ui/tap',
      ),
    }
  : {}

// https://vitejs.dev/config/
export default defineConfig({
  cacheDir: previewCacheDir(__dirname), // #5723: a worktree's preview never clears the main checkout's libraries
  plugins: [
    adminOnlyData(), // #4146: the website quality file is never served or built as a public file
    react(),
    pdfCmaps(), // #5714: the PDF viewer's character maps come from our own site
    VitePWA({
      registerType: 'autoUpdate',
      workbox: {
        // Sitemaps and robots.txt come from the server (#1430), never the cached app shell.
        navigateFallbackDenylist: [/^\/api/, /^\/docs/, /^\/sitemap.*\.xml$/, /^\/robots\.txt$/],
        // The main bundle is ~3 MB; vite-plugin-pwa 2.x fails the build when a
        // precached asset exceeds its 2 MB default. 5 MB leaves headroom.
        maximumFileSizeToCacheInBytes: 5 * 1024 * 1024,
      },
      devOptions: {
        enabled: false
      },
      manifest: {
        name: 'CommunityOne Navigator',
        short_name: 'Navigator',
        description: 'What your local government is deciding, and what you can do about it.',
        theme_color: '#ffffff',
        icons: [
          {
            src: '/communityone_logo_64.png',
            sizes: '64x64',
            type: 'image/png'
          },
          {
            src: '/communityone_logo_192.png',
            sizes: '192x192',
            type: 'image/png'
          },
          {
            src: '/communityone_icon_512.png',
            sizes: '512x512',
            type: 'image/png',
            purpose: 'any maskable'
          }
        ]
      }
    })
  ],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
      ...auiAliases,
    },
  },
  server: {
    port: 5173,
    // Fail loudly if 5173 is taken instead of silently moving to 5174: Google sign-in
    // redirects to 5173, so a hop breaks login with no error (#787).
    strictPort: true,
    // WSL2's inotify often misses edits made from the Linux side, so HMR never
    // fires and the browser keeps serving the build from when Vite started.
    // Polling reliably picks up changes (relaxed interval + ignored dirs cut idle CPU, #6021).
    watch: {
      usePolling: true,
      interval: 1000,
      ignored: ['**/node_modules/**', '**/.git/**', '**/dist/**', '../api/static/**'],
    },
    proxy: {
      '/api': {
        // VITE_API_PROXY points a second dev server at its own API (agents, the a11y checks); 8001 is the default.
        target: process.env.VITE_API_PROXY ?? 'http://localhost:8001',
        changeOrigin: true,
        proxyTimeout: 120_000,
        timeout: 120_000,
        // Don't follow redirects - let browser handle OAuth redirects
        followRedirects: false,
        configure: (proxy: any, _options) => {
          proxy.on('error', (err: any, _req: any, _res: any) => {
            console.log('proxy error', err);
          });
          proxy.on('proxyReq', (proxyReq: any, req: any, _res: any) => {
            console.log('Proxying:', req.method, req.url, '→', proxyReq.path);
          });
        },
      },
      // #3242: the public obituary RSS feed is served by the API outside /api.
      '/obituaries/feed.xml': {
        target: process.env.VITE_API_PROXY ?? 'http://localhost:8001',
        changeOrigin: true,
      },
    },
  },
  build: {
    outDir: '../api/static',
    emptyOutDir: true,
    rolldownOptions: {
      output: {
        codeSplitting: {
          minSize: 20_000,
          groups: [
            { name: 'vendor-react', test: /node_modules\/(react|react-dom|react-router|scheduler)\//, priority: 20 },
            { name: 'vendor-query', test: /node_modules\/@tanstack\//, priority: 15 },
            { name: 'vendor-maps', test: /node_modules\/(leaflet|react-leaflet|@react-leaflet|d3-geo|topojson-client|react-simple-maps)\//, priority: 12 },
            { name: 'vendor-charts', test: /node_modules\/(recharts|d3-shape|d3-scale|d3-sankey|d3-interpolate|d3-array|d3-color|d3-format|d3-path|d3-time|d3-time-format|victory-vendor)\//, priority: 12 },
            { name: 'vendor-icons', test: /node_modules\/(@heroicons|lucide-react)\//, priority: 10 },
            {
              name: 'app-shared',
              test: /web_app\/src\/((api|contexts|hooks|types|data)\/|lib\/(?!dotMatrix)|utils\/(?!heroZoom)|components\/((feed|home|loading|ui|common|layout)\/|(?!(DocumentViewer|MeetingChat|FollowTheMoney|MoneyGameModal|PlaceClusterMap)\b)[^/]+\.(ts|tsx)$))/,
              minShareCount: 2,
              priority: 5,
            },
          ],
        },
      },
    },
  },
  test: {
    onUnhandledError: (error) => (isLeafletWithoutWindow(error) ? false : undefined), // #5972
  },
})

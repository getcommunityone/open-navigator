// Data files only admins may read (#4146). The website quality snapshot used to sit in web_app/public/data, so anyone could
// download it. It is now written outside this folder and served by GET /api/jurisdiction-mapping/quality-snapshot. An old
// copy can still be in public/data: the dev and preview servers answer 404 for it, and a build leaves it out of its output.
// The API refuses the same name (api/admin_only_files.py).
import fs from 'fs'
import path from 'path'
import type { Plugin } from 'vite'

export const ADMIN_ONLY_FILES = ['jurisdiction_mapping_quality.json']

/** True when any part of the URL's path is an admin-only file (encoded or not, and with a trailing slash or query). */
export function isAdminOnlyFile(url: string): boolean {
  let p = url.split(/[?#]/)[0]
  try {
    p = decodeURIComponent(p)
  } catch {
    // A malformed escape: compare the raw path.
  }
  return p.split(/[\\/]/).some((part) => ADMIN_ONLY_FILES.includes(part.toLowerCase()))
}

type Res = { statusCode: number; setHeader: (k: string, v: string) => void; end: (body: string) => void }

export function refuseAdminOnlyFiles(req: { url?: string }, res: Res, next: () => void): void {
  if (!isAdminOnlyFile(req.url ?? '')) return next()
  res.statusCode = 404
  res.setHeader('Content-Type', 'application/json')
  res.setHeader('Cache-Control', 'no-store')
  res.end('{"detail":"Not Found"}')
}

/** Vite copies public/ whole, so the build's own copy of the file is taken out of the output folder. */
export function dropAdminOnlyFiles(outDir: string): void {
  for (const name of ADMIN_ONLY_FILES) fs.rmSync(path.join(outDir, 'data', name), { force: true })
}

export function adminOnlyData(): Plugin {
  let outDir = ''
  return {
    name: 'admin-only-data',
    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir)
    },
    configureServer(server) {
      server.middlewares.use(refuseAdminOnlyFiles)
    },
    configurePreviewServer(server) {
      server.middlewares.use(refuseAdminOnlyFiles)
    },
    writeBundle() {
      dropAdminOnlyFiles(outDir)
    },
  }
}

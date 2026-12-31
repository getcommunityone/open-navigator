// pdf.js needs its character maps to draw the text of some PDFs. They are served from our own site at /assets/pdf-cmaps/
// (#5714), not from another host: the dev server reads them from pdfjs-dist, and the build copies them into its output.
// Under /assets/, which the API serves as files.
import fs from 'fs'
import path from 'path'
import type { Plugin } from 'vite'

export const CMAP_FOLDER = 'assets/pdf-cmaps'

/** The map file a request names, or null for anything else (no folders, no way out of the folder). */
export function cmapName(url: string): string | null {
  const name = url.split(/[?#]/)[0].replace(/^\//, '')
  return /^[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*\.bcmap$/.test(name) ? name : null
}

export function pdfCmaps(): Plugin {
  let from = ''
  return {
    name: 'pdf-cmaps',
    configResolved(config) {
      from = path.resolve(config.root, 'node_modules/pdfjs-dist/cmaps')
    },
    configureServer(server) {
      server.middlewares.use(`/${CMAP_FOLDER}`, (req, res, next) => {
        const name = cmapName(req.url ?? '')
        if (!name || !fs.existsSync(path.join(from, name))) return next()
        res.setHeader('Content-Type', 'application/octet-stream')
        fs.createReadStream(path.join(from, name)).pipe(res)
      })
    },
    generateBundle() {
      // The whole folder, its licence included.
      for (const name of fs.readdirSync(from)) {
        this.emitFile({ type: 'asset', fileName: `${CMAP_FOLDER}/${name}`, source: fs.readFileSync(path.join(from, name)) })
      }
    },
  }
}

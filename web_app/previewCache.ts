import fs from 'fs'
import path from 'path'

/**
 * Where Vite keeps its prepared libraries (#5723). A git worktree links its `node_modules` to the main checkout's, so the
 * usual `node_modules/.vite` is the folder the site on port 5173 is served from, and a preview would clear it. With a
 * link, the preview uses a folder of its own. With a real folder (the main checkout, CI), Vite's default stays.
 */
export function previewCacheDir(webApp: string): string | undefined {
  const linked = fs.lstatSync(path.join(webApp, 'node_modules'), { throwIfNoEntry: false })?.isSymbolicLink()
  return linked ? path.join(webApp, '.vite-cache') : undefined
}

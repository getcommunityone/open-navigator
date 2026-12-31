// @vitest-environment node
// #5723: a preview started in a worktree never writes in the main checkout's node_modules/.vite.
import fs from 'fs'
import os from 'os'
import path from 'path'
import { resolveConfig } from 'vite'
import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import { previewCacheDir } from './previewCache'

let root = ''
beforeEach(() => {
  root = fs.mkdtempSync(path.join(os.tmpdir(), 'preview-cache-'))
  fs.mkdirSync(path.join(root, 'main/node_modules'), { recursive: true })
  fs.mkdirSync(path.join(root, 'worktree'))
  for (const app of ['main', 'worktree']) fs.writeFileSync(path.join(root, app, 'package.json'), '{}')
  fs.symlinkSync(path.join(root, 'main/node_modules'), path.join(root, 'worktree/node_modules'))
})
afterEach(() => fs.rmSync(root, { recursive: true, force: true }))

/** The folder Vite itself settles on, with our setting applied. */
const used = async (app: string) => {
  const dir = path.join(root, app)
  return (await resolveConfig({ root: dir, configFile: false, cacheDir: previewCacheDir(dir) }, 'serve')).cacheDir
}

describe('where a preview keeps its prepared libraries', () => {
  it('is a folder of its own when node_modules is a link', async () => {
    expect(await used('worktree')).toBe(path.join(root, 'worktree/.vite-cache'))
  })

  it("is Vite's default when node_modules is a real folder, or missing", async () => {
    expect(previewCacheDir(path.join(root, 'main'))).toBeUndefined()
    expect(await used('main')).toBe(path.join(root, 'main/node_modules/.vite'))
    expect(previewCacheDir(path.join(root, 'nowhere'))).toBeUndefined()
  })

  it('is what vite.config.ts uses, and git ignores the folder', () => {
    expect(fs.readFileSync(path.resolve(__dirname, 'vite.config.ts'), 'utf8')).toContain('cacheDir: previewCacheDir(__dirname),')
    expect(fs.readFileSync(path.resolve(__dirname, '.gitignore'), 'utf8').split('\n')).toContain('.vite-cache/')
  })
})

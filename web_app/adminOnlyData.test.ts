// #4146: the website quality file is a 404 on the dev server and is left out of a build.
import fs from 'fs'
import os from 'os'
import path from 'path'
import { describe, expect, it, vi } from 'vitest'
import { adminOnlyData, dropAdminOnlyFiles, isAdminOnlyFile, refuseAdminOnlyFiles } from './adminOnlyData'

const FILE = 'jurisdiction_mapping_quality.json'
const ask = (url: string) => {
  const res = { statusCode: 200, setHeader: vi.fn(), end: vi.fn() }
  const next = vi.fn()
  refuseAdminOnlyFiles({ url }, res, next)
  return { res, next }
}

describe('the dev server', () => {
  it.each([`/data/${FILE}`, `/data/${FILE}?t=1`, `/data/${FILE}/`, `/data//${FILE}`, '/data/jurisdiction%5Fmapping_quality.json'])(
    'answers 404 for %s',
    (url) => {
      const { res, next } = ask(url)
      expect(res.statusCode).toBe(404)
      expect(next).not.toHaveBeenCalled()
    },
  )
  it('passes every other file on', () => {
    for (const url of ['/data/census-map/manifest.json', '/', '/admin/jurisdiction-quality', '/%E0%A4%A']) {
      const { res, next } = ask(url)
      expect(next).toHaveBeenCalledOnce()
      expect(res.statusCode).toBe(200)
    }
    expect(isAdminOnlyFile('/api/jurisdiction-mapping/quality-snapshot')).toBe(false)
  })
  it('installs on both the dev and the preview server', () => {
    const plugin = adminOnlyData() as unknown as Record<'configureServer' | 'configurePreviewServer', (s: unknown) => void>
    for (const hook of ['configureServer', 'configurePreviewServer'] as const) {
      const use = vi.fn()
      plugin[hook]({ middlewares: { use } })
      expect(use).toHaveBeenCalledWith(refuseAdminOnlyFiles)
    }
  })
})

it('a build drops only that file from its output', () => {
  const out = fs.mkdtempSync(path.join(os.tmpdir(), 'admin-only-'))
  fs.mkdirSync(path.join(out, 'data'))
  for (const f of [FILE, 'other.json']) fs.writeFileSync(path.join(out, 'data', f), '{}')
  dropAdminOnlyFiles(out)
  expect(fs.readdirSync(path.join(out, 'data'))).toEqual(['other.json'])
  dropAdminOnlyFiles(out) // none there: no error
})

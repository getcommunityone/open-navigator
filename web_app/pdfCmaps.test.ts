// #5714: the PDF viewer's character maps come from our own site.
import fs from 'fs'
import path from 'path'
import { describe, expect, it } from 'vitest'
import { CMAP_FOLDER, cmapName, pdfCmaps } from './pdfCmaps'

describe('PDF character maps', () => {
  it('names only a map file', () => {
    expect(cmapName('/Adobe-Japan1-UCS2.bcmap')).toBe('Adobe-Japan1-UCS2.bcmap')
    expect(cmapName('/78-EUC-H.bcmap?v=1')).toBe('78-EUC-H.bcmap')
    for (const bad of ['/../package.json', '/..%2f..%2f.env', '/sub/x.bcmap', '/LICENSE', '/']) expect(cmapName(bad)).toBeNull()
  })

  it('puts every map of pdfjs-dist into the build, under /assets/', () => {
    const made: { fileName: string }[] = []
    const plugin = pdfCmaps() as unknown as { configResolved: (c: { root: string }) => void; generateBundle: () => void }
    plugin.configResolved({ root: path.resolve(__dirname) })
    plugin.generateBundle.call({ emitFile: (f: { fileName: string }) => made.push(f) })
    expect(made.length).toBe(fs.readdirSync(path.resolve(__dirname, 'node_modules/pdfjs-dist/cmaps')).length)
    expect(made.every((f) => f.fileName.startsWith(`${CMAP_FOLDER}/`))).toBe(true)
    expect(made.some((f) => f.fileName === `${CMAP_FOLDER}/Adobe-Japan1-UCS2.bcmap`)).toBe(true)
  })
})

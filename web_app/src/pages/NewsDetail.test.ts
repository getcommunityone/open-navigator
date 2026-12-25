import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// The page fetches in an effect, which a static render doesn't run, so its words are checked in the source.
const source = readFileSync(new URL('./NewsDetail.tsx', import.meta.url), 'utf8')

describe('news story page (#5294)', () => {
  it('says the archive link is the saved homepage, not the article', () => {
    expect(source).toContain("const ARCHIVE_LABEL = 'Saved homepage at the Internet Archive'")
    expect(source).toContain('{ARCHIVE_LABEL}')
    expect(source).toContain("c.kind === 'archive' ? ARCHIVE_LABEL : c.label")
    expect(source).not.toContain('archived copy')
    expect(source).not.toContain('archive.org snapshot')
  })
})

import { describe, expect, it } from 'vitest'
import { newsToCardFields } from './newsSearch'

describe('newsToCardFields (#1941)', () => {
  const row = {
    title: 'Council weighs Flock cameras',
    description: 'Council weighs <mark>Flock</mark> cameras',
    url: 'https://example.com/story',
    metadata: { source: 'Example Times', date: '2026-11-20', state_code: 'AL', jurisdiction: 'Tuscaloosa' },
  }

  it('carries the marked headline, publisher, place, date and external link', () => {
    const f = newsToCardFields(row)
    expect(f.h).toBe('Council weighs Flock cameras')
    expect(f.excerptText).toBe('Council weighs <mark>Flock</mark> cameras')
    expect(f.juris).toBe('Example Times · Tuscaloosa')
    expect(f.when).toBe('Nov 2026')
    expect(f.date).toBe('2026-11-20')
    expect(f.stateCode).toBe('AL')
    expect(f.external).toBe(true)
  })

  it('omits what the row lacks instead of inventing it', () => {
    const f = newsToCardFields({ title: 'T', metadata: { source: null, date: null, state_code: 'GA' } })
    expect(f.juris).toBe('GA')
    expect(f.when).toBe('')
    expect(f.date).toBeUndefined()
    expect(f.excerptText).toBeUndefined()
  })

  it('never treats a non-http link as a story link', () => {
    expect(newsToCardFields({ title: 'T', url: 'javascript:alert(1)' }).external).toBe(false)
    expect(newsToCardFields({ title: 'T', url: '/meetings/1' }).url).toBeUndefined()
  })

  it('says a pasted story\'s link is a search for the headline, not the article (#3199)', () => {
    const f = newsToCardFields({ ...row, url: 'https://www.google.com/search?q=%22x%22', metadata: { ...row.metadata, url_kind: 'search' } })
    expect(f.searchLink).toBe(true)
    expect(f.juris).toBe('Example Times · Tuscaloosa · opens a search for the headline')
    expect(newsToCardFields(row).searchLink).toBe(false)
  })
})

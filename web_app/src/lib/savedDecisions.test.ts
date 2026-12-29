// @vitest-environment node
// The saved list on this device (#5475). Every record here is a test stand-in.
import { afterEach, describe, expect, it, vi } from 'vitest'

type Lib = typeof import('./savedDecisions')

/** A browser's storage, or one that refuses to write. */
function storage(refuse = false) {
  const kept = new Map<string, string>()
  return {
    kept,
    getItem: (k: string) => kept.get(k) ?? null,
    setItem: (k: string, v: string) => {
      if (refuse) throw new Error('refused')
      kept.set(k, v)
    },
  }
}

/** The file fresh, on a browser with this storage. */
async function open(store: ReturnType<typeof storage> | null): Promise<Lib> {
  vi.resetModules()
  if (store) vi.stubGlobal('window', { localStorage: store, addEventListener: () => {}, removeEventListener: () => {} })
  return import('./savedDecisions')
}

const entry = (id: string) => ({ id, headline: `Decision ${id}`, place: 'Testville, AL', date: '2026-01-02' })

afterEach(() => vi.unstubAllGlobals())

describe('saved decisions', () => {
  it('saves a decision under the agreed key and takes it off again', async () => {
    const store = storage()
    const lib = await open(store)
    expect(lib.isSaved('d1')).toBe(false)
    expect(lib.toggleSaved(entry('d1'), new Date('2026-01-03T10:00:00Z'))).toBe(true)
    expect(lib.isSaved('d1')).toBe(true)
    expect(JSON.parse(store.kept.get('saved-decisions')!)).toEqual([
      { id: 'd1', headline: 'Decision d1', place: 'Testville, AL', date: '2026-01-02', saved_at: '2026-01-03T10:00:00.000Z' },
    ])
    expect(lib.toggleSaved(entry('d1'))).toBe(false)
    expect(lib.listSaved()).toEqual([])
  })

  it('survives a reload: a fresh page reads what the last one saved', async () => {
    const store = storage()
    ;(await open(store)).toggleSaved(entry('d1'))
    const again = await open(store)
    expect(again.listSaved().map((d) => d.id)).toEqual(['d1'])
  })

  it('lists the newest first and keeps only the words the card showed', async () => {
    const lib = await open(storage())
    lib.toggleSaved(entry('d1'))
    lib.toggleSaved({ ...entry('d2'), email: 'someone@example.test' } as never)
    expect(lib.listSaved().map((d) => d.id)).toEqual(['d2', 'd1'])
    expect(Object.keys(lib.listSaved()[0]).sort()).toEqual(['date', 'headline', 'id', 'place', 'saved_at'])
  })

  it('holds 200 at most: one more drops the oldest', async () => {
    const lib = await open(storage())
    for (let i = 0; i < lib.MAX_SAVED + 1; i++) lib.toggleSaved(entry(`d${i}`))
    const ids = lib.listSaved().map((d) => d.id)
    expect(ids).toHaveLength(200)
    expect(ids[0]).toBe('d200')
    expect(ids).not.toContain('d0')
  })

  it('puts a removed one back where it was, with the time it was first saved (#5593)', async () => {
    const store = storage()
    const lib = await open(store)
    for (const [id, day] of [['d1', '01'], ['d2', '02'], ['d3', '03']]) lib.toggleSaved(entry(id), new Date(`2026-01-${day}T10:00:00Z`))
    const before = store.kept.get('saved-decisions')
    for (const at of [0, 1, 2]) {
      const gone = lib.listSaved()[at]
      lib.toggleSaved(gone)
      expect(lib.listSaved()).toHaveLength(2)
      lib.restoreSaved(gone, at)
      expect(store.kept.get('saved-decisions')).toBe(before)
    }
    // Saved again since: one row, not two.
    lib.restoreSaved(lib.listSaved()[0], 2)
    expect(store.kept.get('saved-decisions')).toBe(before)
  })

  it('keeps the list while the page is open when the browser refuses storage', async () => {
    const lib = await open(storage(true))
    expect(lib.toggleSaved(entry('d1'))).toBe(true)
    expect(lib.isSaved('d1')).toBe(true)
    expect(lib.toggleSaved(entry('d1'))).toBe(false)
    expect(lib.isSaved('d1')).toBe(false)
  })

  it('reads nothing from stored text that is not a list of decisions', async () => {
    const store = storage()
    store.kept.set('saved-decisions', '{"id":"d1"}')
    expect((await open(store)).listSaved()).toEqual([])
    store.kept.set('saved-decisions', 'not json')
    expect((await open(store)).listSaved()).toEqual([])
    store.kept.set('saved-decisions', JSON.stringify([{ id: 'd1' }, { id: 'd2', headline: 'Kept', place: '', saved_at: '2026-01-03T10:00:00.000Z' }]))
    expect((await open(store)).listSaved()).toEqual([{ id: 'd2', headline: 'Kept', place: '', date: null, saved_at: '2026-01-03T10:00:00.000Z' }])
  })

  it('saves nothing, and does not fail, where there is no browser', async () => {
    const lib = await open(null)
    expect(lib.listSaved()).toEqual([])
  })

  it('saves a decision card by its own page, and has nothing to save for any other card', async () => {
    const lib = await open(null)
    expect(lib.cardEntry({ url: '/decisions/d1', h: 'Test decision', juris: 'Testville, AL', date: '2026-01-02' })).toEqual({
      id: 'd1', headline: 'Test decision', place: 'Testville, AL', date: '2026-01-02',
    })
    expect(lib.cardEntry({ url: '/decisions/d1', h: 'Test decision', juris: 'Testville' })?.date).toBeNull()
    expect(lib.cardEntry({ url: '/meetings/5', h: 'A meeting', juris: 'Testville' })).toBeNull()
    expect(lib.cardEntry({ h: 'No page', juris: 'Testville' })).toBeNull()
  })

  it('reads the id from our own decision links only', async () => {
    const lib = await open(null)
    expect(lib.decisionIdFromUrl('/decisions/abc123')).toBe('abc123')
    expect(lib.decisionIdFromUrl('/decisions/a%20b?from=home')).toBe('a b')
    expect(lib.decisionIdFromUrl('/meetings/5')).toBeNull()
    expect(lib.decisionIdFromUrl('https://example.test/decisions/abc')).toBeNull()
    expect(lib.decisionIdFromUrl(undefined)).toBeNull()
  })
})

describe('a saved meeting (#5569)', () => {
  it('sits in the same list as the decisions, and each row opens its own page', async () => {
    const lib = await open(storage())
    expect(lib.meetingEntryId('/meetings/82196?t=30#summary')).toBe('meetings/82196')
    lib.toggleSaved(entry('abc'))
    lib.toggleSaved(entry(lib.meetingEntryId('/meetings/82196')))
    expect(lib.listSaved().map((d) => lib.savedPath(d))).toEqual(['/meetings/82196', '/decisions/abc'])
    expect(lib.savedPath({ id: 'meetings/video/abcdefghijk' })).toBe('/meetings/video/abcdefghijk')
    expect(lib.isSaved('meetings/82196')).toBe(true)
  })
})

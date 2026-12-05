import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { DATA_CENTER_STORY } from './dataStory'
import { RECORD_NAMES, recordFor, recordKind, recordLink, recordName, type RecordKind } from './recordNames'

describe('record links from the story (#1696)', () => {
  it('keeps state and city on the section anchor', () => {
    expect(recordLink('jobs', { stateCode: 'AL', city: 'Tuscaloosa' })).toBe('/data-centers?state=AL&city=Tuscaloosa#jobs-promised-heading')
    expect(recordLink('upcoming', { stateCode: 'AL', city: 'Mobile County' })).toBe('/data-centers?state=AL&city=Mobile+County#hearings-heading')
  })
  it('keeps a state alone', () => {
    expect(recordLink('gatherings', { stateCode: 'AL', city: null })).toBe('/data-centers?state=AL#community-events-heading')
  })
  it('national has no query, only the anchor', () => {
    expect(recordLink('agendas', {})).toBe('/data-centers#agenda-heading')
  })
  it('a city without a state is dropped, as scopeQuery does', () => {
    expect(recordLink('sites', { city: 'Tuscaloosa' })).toBe('/data-centers#sites-heading')
  })
  it('a screen with no section has no link', () => {
    expect(recordLink('concerns', { stateCode: 'AL' })).toBeNull()
    expect(recordFor('overview', {})).toBeNull()
    expect(recordKind('voices')).toBeNull()
  })
})

describe('one name per record (#1696)', () => {
  it('the story screens carry the shared names', () => {
    for (const kind of Object.keys(RECORD_NAMES) as RecordKind[]) {
      if (kind === 'upcoming') continue
      const screen = DATA_CENTER_STORY.find((s) => s.id === kind)
      expect(screen?.eyebrow, kind).toBe(recordName(kind))
    }
  })
  it('Coming up keeps its wider name: it lists state bills as well as the hearings its link opens', () => {
    expect(DATA_CENTER_STORY.find((s) => s.id === 'upcoming')?.eyebrow).toBe('Coming up')
    expect(recordFor('upcoming', { stateCode: 'AL' })).toEqual({ to: '/data-centers?state=AL#hearings-heading', name: 'Hearings coming up' })
  })
  it('/data-centers headings and ids come from the same module', () => {
    const src = readFileSync(new URL('../pages/DataCenters.tsx', import.meta.url), 'utf8')
    for (const kind of Object.keys(RECORD_NAMES) as RecordKind[]) {
      expect(src).toContain(`id={RECORD_NAMES.${kind}.anchor}`)
      expect(src).toContain(`recordName('${kind}')`)
    }
  })
})

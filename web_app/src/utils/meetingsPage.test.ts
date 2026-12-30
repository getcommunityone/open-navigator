import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { MEETING_BODIES, MEETING_THEMES, meetingsView, pickedFilters, sinceDay, themeLabel, venue, voteOnRecord, withFilter, withoutFilters, withState } from './meetingsPage'

const sp = (s = '') => new URLSearchParams(s)

describe('what /meetings reads from its address (#5596)', () => {
  it('starts on the state of the reader’s saved town, or on all states', () => {
    expect(meetingsView(sp(), 'AL')).toMatchObject({ state: 'AL', place: 'Alabama' })
    expect(meetingsView(sp(), null)).toMatchObject({ state: null, place: 'all states' })
  })

  it('keeps the state in the address over the saved one, and all states when they are asked for', () => {
    expect(meetingsView(sp('state=ga'), 'AL')).toMatchObject({ state: 'GA', place: 'Georgia' })
    expect(meetingsView(sp('scope=national'), 'AL').state).toBeNull()
    expect(meetingsView(sp('state=ZZ'), null).state).toBeNull()
  })

  it('names a town only beside its own state', () => {
    expect(meetingsView(sp('state=AL&city=Testville'), null).city).toBe('Testville')
    expect(meetingsView(sp('city=Testville'), 'AL').city).toBeNull()
  })

  it('reads the four filters, and leaves out a value it doesn’t know', () => {
    const v = meetingsView(sp('topic=zoning_and_land_use&body=council&when=30d&split=1'), null)
    expect(pickedFilters(v).map((f) => f.label)).toEqual(['Zoning and land use', 'City or town council', 'Last 30 days', 'Split vote'])
    expect(pickedFilters(meetingsView(sp('topic=nope&body=x&when=all&split=yes'), null))).toEqual([])
  })

  it('changes the state and keeps the filters; all states is said outright', () => {
    expect(withState(sp('state=AL&city=Testville&topic=x'), 'GA').toString()).toBe('topic=x&state=GA')
    expect(withState(sp('state=AL&split=1'), null).toString()).toBe('split=1&scope=national')
    expect(withState(sp('scope=national'), 'AL').toString()).toBe('state=AL')
  })

  it('puts a filter on and takes one or all off, and keeps the state', () => {
    expect(withFilter(sp('state=AL'), 'body', 'council').toString()).toBe('state=AL&body=council')
    expect(withFilter(sp('state=AL&body=council&split=1'), 'body', null).toString()).toBe('state=AL&split=1')
    expect(withoutFilters(sp('state=AL&topic=a&body=b&when=year&split=1')).toString()).toBe('state=AL')
  })
})

describe('the choices', () => {
  it('are the API’s own 18 themes, each once', () => {
    const rules = readFileSync(new URL('../../../api/decision_themes.py', import.meta.url), 'utf8')
    const slugs = [...rules.matchAll(/DecisionTheme\(\s*"([^"]+)"/g)].map((m) => m[1]!.toLowerCase().replace(/[^a-z0-9]+/g, '_'))
    expect(slugs).toHaveLength(18)
    expect(MEETING_THEMES.map((t) => t.value).sort()).toEqual([...slugs].sort())
    expect(new Set(MEETING_THEMES.map((t) => t.label)).size).toBe(18)
    expect(themeLabel('zoning_and_land_use')).toBe('Zoning and land use')
    expect(themeLabel(null)).toBeNull()
  })

  it('are the API’s own kinds of public body', () => {
    const route = readFileSync(new URL('../../../api/routes/meeting_browse.py', import.meta.url), 'utf8')
    const kinds = [.../BodyType = Literal\[([\s\S]*?)\]/.exec(route)![1]!.matchAll(/"([a-z_]+)"/g)].map((m) => m[1]!)
    expect(MEETING_BODIES.map((b) => b.value).sort()).toEqual(kinds.sort())
  })
})

describe('the words', () => {
  it('counts "When" from the reader’s own day', () => {
    const day = new Date(2026, 11, 29, 23, 30)
    expect(sinceDay('30d', day)).toBe('2026-11-29')
    expect(sinceDay('year', day)).toBe('2026-01-01')
    expect(sinceDay(null, day)).toBeUndefined()
  })

  it('gives a vote as it is on record, and says when it is not', () => {
    expect(voteOnRecord(4, 3)).toBe('4–3 vote')
    expect(voteOnRecord(5, 0)).toBe('5–0 vote')
    // One side alone is not a count of the vote.
    expect(voteOnRecord(null, 1)).toBe('1 No vote on record')
    expect(voteOnRecord(6, null)).toBe('6 Yes votes on record')
    for (const none of [null, 0, undefined]) expect(voteOnRecord(none, none)).toBe('No vote count on record')
  })

  it('gives a room or a hall, never a web address or a passcode', () => {
    expect(venue('Test Hall')).toBe('Test Hall')
    for (const no of [null, ' ', 'https://example.gov/join', 'Online, passcode 123']) expect(venue(no)).toBeNull()
  })
})

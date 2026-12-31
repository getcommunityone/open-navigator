import { describe, expect, it } from 'vitest'
import type { DataCenterCommentMetrics } from '../../api/dataCenters'
import type { TopicQuestionReadings } from '../../api/questionReadings'
import routesData from '../../data/seo/routes.json'
import { asQuestion, atTown, bannerLine, cityCountyNote, companiesTitle, concernsTitle, governmentsWords, NAME_FITS, placeCircles, SAY_PATH, SAY_TOPICS, sayCounts, sayHref, sayScope, scopeLabel, sideRows, sidesLegend, sidesTitle, STATE_CHOICES, topWords } from './sayWords'

// Test values only: none of this is served.
const metrics = (over: Record<string, unknown> = {}) =>
  ({ year: '2026', comments: 40, meetings: 25, governments: 9, concerns: [{ key: 'a', label: 'Test noise', count: 12, share: 0.3 }, { key: 'b', label: 'Test water', count: 5, share: 0.1 }], companies: [], ...over }) as unknown as DataCenterCommentMetrics

const readings = (sides: Record<string, [number, number, number]>, questions: { slug: string; label: string; for_label: string; against_label: string }[]) =>
  ({ questions, sides_by_question: Object.fromEntries(Object.entries(sides).map(([k, [f, b, a]]) => [k, { public_for: f, public_both: b, public_against: a, governments: 3 }])) }) as unknown as TopicQuestionReadings

const q = (slug: string, f = 'Wants it', a = 'Against it') => ({ slug, label: `do ${slug}`, for_label: f, against_label: a })
const pick = (s: string) => sayScope(new URLSearchParams(s))

describe('what the URL picks', () => {
  it('reads the topic and the state, and says exactly them', () => {
    const s = pick('topic=short-term-rentals&state=ga')
    expect([s.topic.slug, s.state, s.stateName, scopeLabel(s)]).toEqual(['short-term-rentals', 'GA', 'Georgia', 'Short-term rentals · Georgia'])
    expect(scopeLabel(pick(''))).toBe('Data centers · National')
  })
  it('falls back to what it says for a topic or state we don’t know', () => {
    expect(scopeLabel(pick('topic=nope&state=ZZ'))).toBe('Data centers · National')
  })
  it('links by topic and state, on the page’s own path', () => {
    expect(sayHref('data-centers')).toBe('/what-people-say?topic=data-centers')
    expect(sayHref('data-centers', 'GA')).toBe('/what-people-say?topic=data-centers&state=GA')
    expect(sayHref('data-centers', 'GA', 'Testville')).toBe('/what-people-say?topic=data-centers&state=GA&city=Testville')
    // A town with no state names no place we could find.
    expect(sayHref('data-centers', null, 'Testville')).toBe('/what-people-say?topic=data-centers')
    expect(pick('state=GA&city=Testville').city).toBe('Testville')
    expect(pick('city=Testville').city).toBeNull()
    expect(STATE_CHOICES).toHaveLength(51)
    expect(STATE_CHOICES.every((s) => s.name.length > 2)).toBe(true)
  })
  it('is held to a town once its record is read, and every word is the record’s (#5831)', () => {
    const url = pick('state=ga&city=testville&town=testville_1300001')
    expect([url.city, url.townId, url.town]).toEqual(['testville', 'testville_1300001', null])
    const s = atTown(url, { jurisdiction_id: 'testville_1300001', name: 'Testville (Test County)', state_code: 'GA' })
    expect(s.town).toEqual({ id: 'testville_1300001', name: 'Testville' })
    expect(scopeLabel(s)).toBe('Data centers · Testville, Georgia')
    expect(sayHref('data-centers', s.state, s.city, s.townId)).toBe('/what-people-say?topic=data-centers&state=GA&city=Testville&town=testville_1300001')
    // No record: the state, as its label says. An id with no town and state beside it is no place.
    expect(scopeLabel(atTown(url, null))).toBe('Data centers · Georgia')
    expect(pick('town=testville_1300001').townId).toBeNull()
    expect(sayHref('data-centers', 'GA', null, 'testville_1300001')).toBe('/what-people-say?topic=data-centers&state=GA')
  })
  it('names the governments a town’s count is made of, and counts the school boards when there are two or more', () => {
    const g = (name: string, jurisdiction_type: string) => ({ jurisdiction_id: name, name, jurisdiction_type })
    const at = (...governments: ReturnType<typeof g>[]) => governmentsWords({ jurisdiction_id: 'x', name: 'Testville', state_code: 'GA', governments })
    expect(at(g('Testville', 'city'), g('Test County', 'county'), g('Testville City Schools', 'school_district'))).toBe('Testville, Test County and Testville City Schools')
    expect(at(g('Testville', 'city'), g('Test County', 'county'), g('A', 'school_district'), g('B', 'school_district'))).toBe('Testville, Test County and 2 school districts')
    expect(at(g('Test County', 'county'))).toBe('Test County')
    // Nothing to name: the page then leaves its sentence out.
    expect(at()).toBe('')
  })
  it('says that a city can be in another county too, and says it of no town or county', () => {
    const at = (jurisdiction_type: string) => cityCountyNote({ jurisdiction_id: 'x', name: 'Testville', state_code: 'GA', governments: [{ jurisdiction_id: 'x', name: 'Testville', jurisdiction_type }] })
    expect(at('city')).toMatch(/more than one county.*can be missed\.$/)
    expect([at('town'), at('county')]).toEqual([null, null])
  })
  it('names no topic by one company, and lists each once', () => {
    expect(SAY_TOPICS.map((t) => t.label).join(' ')).not.toMatch(/flock/i)
    expect(new Set(SAY_TOPICS.map((t) => t.slug)).size).toBe(SAY_TOPICS.length)
  })
  it('is in the sitemap', () => {
    expect(routesData.routes.find((r) => r.path === SAY_PATH)?.sitemap).toBe(true)
  })
})

describe('the words', () => {
  it('turns the API’s phrase into a question, without its examples', () => {
    expect(asQuestion('restrict short-term rentals (a cap, moratorium)')).toBe('Restrict short-term rentals?')
    expect(asQuestion('lower a speed limit')).toBe('Lower a speed limit?')
  })
  it('says what came up most, both when two are level, and nothing when more are', () => {
    expect(concernsTitle(metrics())).toBe('Test noise came up most: 12 of 40 speakers in 2026')
    const two = [{ label: 'Test noise', count: 4 }, { label: 'Test water', count: 4 }]
    expect(topWords(two)).toBe('Test noise and test water')
    expect(topWords([...two, { label: 'Test roads', count: 4 }])).toBeNull()
    expect(topWords([])).toBeNull()
    expect(companiesTitle(metrics({ companies: [{ key: 'x', label: 'Test Co', count: 3 }] }))).toBe('Test Co was named most: by 3 of 40 speakers in 2026')
  })
  it('counts who is level, never the word “and” in a name, and keeps a company’s capital', () => {
    expect(concernsTitle(metrics({ concerns: [{ key: 'a', label: 'Test farms and fields', count: 9 }, { key: 'b', label: 'Test roads', count: 4 }] }))).toBe('Test farms and fields came up most: 9 of 40 speakers in 2026')
    expect(concernsTitle(metrics({ concerns: [{ key: 'a', label: 'Test noise', count: 4 }, { key: 'b', label: 'Test water', count: 4 }] }))).toBe('Test noise and test water came up most: 4 each of 40 speakers in 2026')
    expect(companiesTitle(metrics({ companies: [{ key: 'x', label: 'Test Co', count: 3 }, { key: 'y', label: 'Other Co', count: 3 }] }))).toBe('Test Co and Other Co were named most: by 3 each of 40 speakers in 2026')
  })
  it('has no banner count without a count', () => {
    expect(bannerLine(undefined)).toBeNull()
    expect(bannerLine(metrics({ comments: 0 }))).toBeNull()
    expect(sayCounts('data-centers', undefined, undefined)).toBeNull()
  })
})

describe('the sides', () => {
  const d = readings({ x: [3, 2, 25], y: [40, 1, 4], z: [0, 0, 0] }, [q('x'), q('y'), q('z')])
  it('is a row a question, the most meetings first, and none for a question nobody took a side on', () => {
    expect(sideRows(d).map((r) => [r.slug, r.sided])).toEqual([['y', 45], ['x', 30]])
  })
  it('leads with the question the line at the top counts, so the two give the same meetings', () => {
    const asked = { ...d, question: 'x' }
    expect(sideRows(asked).map((r) => r.slug)).toEqual(['x', 'y'])
    expect(sidesTitle(sideRows(asked))).toContain('of 30 meetings')
  })
  it('titles the biggest row by its count of meetings, in the question’s own words, never as a verdict on a place', () => {
    expect(sidesTitle(sideRows(d))).toBe('At 40 of 45 meetings, public speakers who took a side all took the same one: “Wants it”')
    expect(sidesTitle(sideRows(readings({ x: [1, 9, 2] }, [q('x')])))).toBe('At 9 of 12 meetings, public speakers spoke on both sides')
    expect(sidesTitle(sideRows(readings({ x: [5, 1, 5] }, [q('x')])))).toBe('Which side public speakers took at 11 meetings')
    expect(sidesTitle(sideRows(d))).not.toMatch(/America|opposes|hates|loves|most people/i)
  })
  it('has a key that names every colour drawn, also where one question’s “for” is another’s red', () => {
    expect(sidesLegend(sideRows(d)).map((l) => l.label)).toEqual(['Only speakers for it', 'Both sides spoke', 'Only speakers against it'])
    // homelessness q-enforcement is a "restrict" question (utils/propositionColor): for is drawn red.
    const enforcement = 'homelessness-and-shelters.q-enforcement'
    const spending = 'homelessness-and-shelters.q-spending'
    const rows = sideRows(readings({ [enforcement]: [1, 1, 5], [spending]: [9, 1, 1] }, [q(enforcement, 'Clear them', 'Don’t clear them'), q(spending, 'Spend more', 'Don’t spend more')]))
    const key = sidesLegend(rows)
    expect(key.map((l) => l.label)).toEqual(['Spend more', 'Don’t spend more', 'Clear them', 'Don’t clear them', 'Both sides spoke'])
    expect(key[0]!.color).toBe(key[3]!.color)
    expect(key[1]!.color).toBe(key[2]!.color)
    expect(key[0]!.color).not.toBe(key[1]!.color)
  })
})

describe('the picture', () => {
  const W = 700
  const H = 460
  const check = (counts: number[]) => {
    const c = placeCircles(counts.map((count, i) => ({ key: `k${i}`, count })), W, H)
    expect(c).toHaveLength(counts.length)
    for (const a of c) {
      expect(a.x - a.room).toBeGreaterThanOrEqual(-0.01)
      expect(a.x + a.room).toBeLessThanOrEqual(W + 0.01)
      expect(a.y - a.room).toBeGreaterThanOrEqual(-0.01)
      expect(a.y + a.room).toBeLessThanOrEqual(H + 0.01)
      expect(a.room).toBeGreaterThan(a.r >= NAME_FITS ? a.r : 44)
      for (const b of c) if (a !== b) expect(Math.hypot(a.x - b.x, a.y - b.y)).toBeGreaterThanOrEqual(a.room + b.room - 0.01)
    }
    return c
  }
  it('gives every subject a circle whose area is its count, with room for its name and a finger, and none over another', () => {
    const c = check([900, 800, 500, 400, 350, 300, 220, 180, 180, 130, 70, 40])
    const by = Object.fromEntries(c.map((x) => [x.key, x.r]))
    expect((by.k0! / by.k3!) ** 2).toBeCloseTo(900 / 400, 5)
  })
  it('fits twelve level ones too, draws the same picture twice, and nothing for nothing', () => {
    check(Array.from({ length: 12 }, () => 5))
    expect(placeCircles([{ key: 'a', count: 3 }, { key: 'b', count: 2 }], W, H)).toEqual(placeCircles([{ key: 'a', count: 3 }, { key: 'b', count: 2 }], W, H))
    expect(placeCircles([], W, H)).toEqual([])
  })
})

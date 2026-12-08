import { describe, expect, it } from 'vitest'
import type { YoyResponse, YoyTopic } from '../api/topicsYoy'
import { buildHotPills, parsePillSort, pillBadgeText, pinFirst, rankByMeetings, allTopicPills, storyRow, headerRowPills, menuTopicPills, ROW_LIMIT, sortHotPills, topicHeated, topicRise } from './hotTopics'

const topic = (o: Partial<YoyTopic> & { slug: string }): YoyTopic => ({
  topic_id: 1, name: o.slug, source: 'civicsearch', has_story: false, year_a: '2025', year_b: '2026',
  meetings_a: 10, meetings_b: 10, recorded_a: 100, recorded_b: 100, share_a: 0.1, share_b: 0.1, comparable: true,
  heat_rated: 0, heat_mean: null, ...o,
})
const yoy = (topics: YoyTopic[]): YoyResponse => ({
  scope: { level: 'national', state_code: null, state: null, city: null }, year_a: '2025', year_b: '2026', year_b_through: null,
  year_b_partial: true, recorded_a: 100, recorded_b: 100, thin_year: null, min_meetings: 5, min_recorded_meetings: 20, min_heat_rated: 20, topics,
})
const live = [{ id: 'data-centers', title: 'Data centers' }, { id: 'guns', title: 'Gun control' }]

describe('topicRise / topicHeated', () => {
  it('needs comparable and a 25% share rise', () => {
    expect(topicRise(topic({ slug: 'a', share_a: 0.1, share_b: 0.2 }))).toBeCloseTo(1)
    expect(topicRise(topic({ slug: 'a', share_a: 0.1, share_b: 0.12 }))).toBeNull()
    expect(topicRise(topic({ slug: 'a', share_a: 0.1, share_b: 0.3, comparable: false }))).toBeNull()
    expect(topicRise(topic({ slug: 'a', share_a: 0, share_b: 0.3 }))).toBeNull()
  })
  it('heated only with a mean from the API at or above 3', () => {
    expect(topicHeated(topic({ slug: 'a', heat_mean: 3.7 }))).toBe(3.7)
    expect(topicHeated(topic({ slug: 'a', heat_mean: 2.04 }))).toBeNull()
    expect(topicHeated(topic({ slug: 'a', heat_mean: null }))).toBeNull()
  })
})

describe('buildHotPills', () => {
  it('is just the live stories, in catalog order, with no yoy data', () => {
    const p = buildHotPills(live, undefined)
    expect(p.map((x) => x.id)).toEqual(['data-centers', 'guns'])
    expect(p.every((x) => x.live && x.score === 0 && x.rise == null && x.heat == null)).toBe(true)
  })
  it('adds rising and heated topics, ordered by combined score, live marked', () => {
    const p = buildHotPills(live, yoy([
      topic({ slug: 'data-centers', topic_id: 7, share_a: 0.04, share_b: 0.08, heat_mean: 3.71, heat_rated: 1100, has_story: true }),
      topic({ slug: 'guns', topic_id: 8, share_a: 0.09, share_b: 0.057 }),
      topic({ slug: 'building-setbacks', topic_id: 9, share_a: 0.01, share_b: 0.03 }),
      topic({ slug: 'immigration', topic_id: 10, heat_mean: 4.01, heat_rated: 91 }),
      topic({ slug: 'flat', topic_id: 11 }),
    ]))
    expect(p.map((x) => x.id)).toEqual(['data-centers', 'immigration', 'building-setbacks', 'guns'])
    expect(p[0]).toMatchObject({ live: true, topicId: 7 })
    expect(p[0]!.rise).toBeCloseTo(1)
    expect(p[0]!.heat).toBe(3.71)
    expect(p[2]).toMatchObject({ live: false, heat: null })
    expect(p[1]).toMatchObject({ live: false, rise: null, heat: 4.01, heatRated: 91 })
    expect(p.find((x) => x.id === 'flat')).toBeUndefined()
  })
  it('caps the rising and heated sets and sorts by score', () => {
    const many = Array.from({ length: 20 }, (_, i) => topic({ slug: `t${i}`, topic_id: i, share_a: 0.1, share_b: 0.1 * (1.3 + i * 0.05) }))
    const p = buildHotPills([], yoy(many))
    expect(p).toHaveLength(8)
    expect(p[0]!.id).toBe('t19')
    expect(p.map((x) => x.score)).toEqual([...p.map((x) => x.score)].sort((a, b) => b - a))
  })
  it('recomputes per scope: a different yoy gives a different row', () => {
    const nat = buildHotPills(live, yoy([topic({ slug: 'a', share_a: 0.1, share_b: 0.3 })]))
    const ga = buildHotPills(live, yoy([topic({ slug: 'b', share_a: 0.1, share_b: 0.3 })]))
    expect(nat.map((x) => x.id)).toContain('a')
    expect(ga.map((x) => x.id)).not.toContain('a')
    expect(ga.map((x) => x.id)).toContain('b')
  })
})

describe('pillBadgeText', () => {
  it('states only what is real', () => {
    expect(pillBadgeText({ rise: null, heat: null, heatRated: 0 })).toBe('')
    expect(pillBadgeText({ rise: 0.62, heat: 3.7, heatRated: 1100 })).toContain('up 62%')
    expect(pillBadgeText({ rise: 0.62, heat: 3.7, heatRated: 1100 })).toContain('3.7 of 5 (1,100 rated)')
  })
})

describe('parsePillSort / sortHotPills (#1498)', () => {
  it('reads heat and trending from the URL, else hot', () => {
    expect(parsePillSort('heat')).toBe('heat')
    expect(parsePillSort('trending')).toBe('trending')
    expect(parsePillSort('')).toBe('hot')
    expect(parsePillSort('nope')).toBe('hot')
  })
  it('reorders by heat or by rise without inventing scores', () => {
    const base = buildHotPills(live, yoy([
      topic({ slug: 'data-centers', topic_id: 7, share_a: 0.04, share_b: 0.08, heat_mean: 3.2, heat_rated: 40, has_story: true }),
      topic({ slug: 'guns', topic_id: 8, share_a: 0.09, share_b: 0.057 }),
      topic({ slug: 'building-setbacks', topic_id: 9, share_a: 0.01, share_b: 0.04 }),
      topic({ slug: 'immigration', topic_id: 10, heat_mean: 4.5, heat_rated: 91 }),
    ]))
    expect(sortHotPills(base, 'hot').map((x) => x.id)).toEqual(base.map((x) => x.id))
    expect(sortHotPills(base, 'heat').map((x) => x.id)[0]).toBe('immigration')
    expect(sortHotPills(base, 'trending').map((x) => x.id)[0]).toBe('building-setbacks')
  })
})

// The header's row starts with the site's lead story whatever the ranking (#1800, owner 2026-12-04).
describe('pinFirst', () => {
  const row = [{ id: 'budget' }, { id: 'parking' }, { id: 'data-centers' }, { id: 'guns' }]
  it('moves the pinned topic to the front and keeps the others in their order', () => {
    expect(pinFirst(row, 'data-centers').map((p) => p.id)).toEqual(['data-centers', 'budget', 'parking', 'guns'])
  })
  it('leaves a row alone when the pinned topic is already first, or is not in it', () => {
    expect(pinFirst([{ id: 'data-centers' }, { id: 'guns' }], 'data-centers').map((p) => p.id)).toEqual(['data-centers', 'guns'])
    expect(pinFirst([{ id: 'budget' }, { id: 'guns' }], 'data-centers').map((p) => p.id)).toEqual(['budget', 'guns'])
  })
  it('does not change the list it was given', () => {
    const before = row.map((p) => p.id)
    pinFirst(row, 'data-centers')
    expect(row.map((p) => p.id)).toEqual(before)
  })
})

// The header's row (#1800, owner 2026-12-04): national meetings, most first, the same on every page.
describe('rankByMeetings', () => {
  it('orders by meetings, most first, then by title, without changing its input', () => {
    const row = [{ id: 'a', title: 'Parks', meetings: 5 }, { id: 'b', title: 'Budget', meetings: 90 }, { id: 'c', title: 'Animals', meetings: 5 }]
    expect(rankByMeetings(row).map((p) => p.id)).toEqual(['b', 'c', 'a'])
    expect(row.map((p) => p.id)).toEqual(['a', 'b', 'c'])
  })
})

// #1800 (owner, 2026-12-04): the header ranks EVERY topic by its meetings, not only the rising or heated ones.
describe('allTopicPills', () => {
  it('includes every topic with meetings and every live story, once each', () => {
    const p = allTopicPills(live, yoy([
      topic({ slug: 'property-ownership', topic_id: 1, share_a: 0.1, share_b: 0.1, meetings_b: 3537 } as never),
      topic({ slug: 'data-centers', topic_id: 7, share_a: 0.04, share_b: 0.08, meetings_b: 976, has_story: true } as never),
    ]))
    expect(p.map((x) => x.id).sort()).toEqual(['data-centers', 'guns', 'property-ownership'])
    expect(p.find((x) => x.id === 'property-ownership')!.meetings).toBe(3537)
    expect(p.find((x) => x.id === 'data-centers')!.live).toBe(true)
  })
  it('is just the live stories with no yoy data', () => {
    expect(allTopicPills(live, undefined).map((x) => x.id)).toEqual(['data-centers', 'guns'])
  })
})

// The header's row links to stories only, and education waits for a section of its own (owner, 2026-12-04).
describe('storyRow', () => {
  it('keeps topics with a story and leaves out education', () => {
    const row = [
      { id: 'data-centers', live: true }, { id: 'property-ownership', live: false },
      { id: 'education-schools-students', live: true }, { id: 'traffic-safety', live: true },
    ]
    expect(storyRow(row).map((p) => p.id)).toEqual(['data-centers', 'traffic-safety'])
  })
})

describe('headerRowPills (#1709: chip bar and headline menu share one list)', () => {
  const l = [{ id: 'data-centers', title: 'Data centers' }, { id: 'guns', title: 'Gun control' }, { id: 'rent', title: 'Rent' }]
  const y = yoy([topic({ slug: 'guns', meetings_b: 40 }), topic({ slug: 'rent', meetings_b: 90 }), topic({ slug: 'data-centers', meetings_b: 5 }), topic({ slug: 'no-story', meetings_b: 500 })])
  it('lists stories only, lead first, then by meetings', () => {
    expect(headerRowPills(allTopicPills(l, y), 'data-centers').map((p) => p.id)).toEqual(['data-centers', 'rent', 'guns'])
  })
  it('keeps the viewed topic when it falls past the limit', () => {
    const many = Array.from({ length: 16 }, (_, i) => ({ id: `t${i}`, title: `T${i}`, live: true, meetings: 100 - i }))
    const row = headerRowPills(many as never, 'none', 't15')
    expect(row).toHaveLength(14)
    expect(row[13]!.id).toBe('t15')
  })
})

describe('menuTopicPills (#2472: every live story is in the headline menu)', () => {
  it('lists the top row first, then every other live story by meetings', async () => {
    const { storyTopicOptions } = await import('./storyNav')
    const n = ROW_LIMIT + 3
    const l = Array.from({ length: n }, (_, i) => ({ id: `t${i}`, title: `Topic ${i}` }))
    const y = yoy(l.map((s, i) => topic({ slug: s.id, meetings_b: 1000 - i })))
    const pills = allTopicPills(l, y)
    const menu = menuTopicPills(pills, 't0')
    expect(menu.map((p) => p.id).sort()).toEqual(l.map((s) => s.id).sort())
    expect(menu.slice(ROW_LIMIT).map((p) => p.id)).toEqual(['t14', 't15', 't16'])
    expect(headerRowPills(pills, 't0')).toHaveLength(ROW_LIMIT)
    const opts = storyTopicOptions(menu, 't0', 'Topic 0', ROW_LIMIT)
    expect(opts.map((o) => o.value).sort()).toEqual(l.map((s) => s.id).sort())
    expect(opts.filter((o) => o.group === 'More topics').map((o) => o.value)).toEqual(['t14', 't15', 't16'])
  })
})

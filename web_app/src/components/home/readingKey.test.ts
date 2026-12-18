import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { BOX_COLORS, MEETING_GREYS } from './storyColors'
import { COMPARE_WORDS, shownFill, DEFAULT_NEUTRAL, DIVERGENCE_COLORS, NOT_CHECKED, effectiveSide, READING_WORDS, areaReading, compareReading, compareScopeLabel, compareSide, divergenceNote, divergentAreas, parseCompare, resolveCompare, writeCompare, readingFill, readingLine, sumReadings, topicReadingKey, countyReadingKey, type AreaReading, readingColor, readingThin, readingSquareSplit } from './readingKey'
import { NEITHER_COLOR } from './shapeMeasure'
import { topicStanceForMap } from '../../utils/topicStance'
import type { DivergenceArea, TopicDivergence, TopicStanceMap } from '../../api/topics'

const r = (o: Partial<AreaReading>): AreaReading => ({ read: 5, for: 0, against: 0, split: 0, silent: 0, publishable: true, ...o })

describe('readingFill: the one colour rule (#2016)', () => {
  it('colours teal or red only where publishable, by the majority of for vs against', () => {
    expect(readingFill(r({ for: 4, against: 1 }))).toBe('for')
    expect(readingFill(r({ for: 1, against: 4 }))).toBe('against')
  })
  it('is plum for a tie, a split, silence, or nothing for or against', () => {
    expect(readingFill(r({ for: 2, against: 2 }))).toBe('neutral')
    // Alabama homelessness, 2026-12-05: 2 for, 1 against, 145 silent is talked about, not mostly for
    expect(readingFill(r({ for: 2, against: 1, silent: 145 }))).toBe('neutral')
    expect(readingFill(r({ for: 3, against: 1, split: 2 }))).toBe('neutral')
    expect(readingFill(r({ split: 4 }))).toBe('neutral')
    expect(readingFill(r({ silent: 5 }))).toBe('neutral')
  })
  it('below the floor shows a one-sided small sample light (#2141); never a side when not validated', () => {
    expect(readingFill(r({ for: 3, against: 0, publishable: false, publishReason: 'below_floor' }))).toBe('for')
    expect(readingThin(r({ for: 3, against: 0, publishable: false, publishReason: 'below_floor' }))).toBe(true)
    expect(readingFill(r({ for: 2, against: 1, publishable: false, publishReason: 'below_floor' }))).toBe('neutral')
    expect(readingFill(r({ for: 3, publishable: false, publishReason: 'not_validated' }))).toBe('neutral')
  })
  it('is null (grey by meetings) with no meeting read', () => {
    expect(readingFill(r({ read: 0 }))).toBeNull()
    expect(readingFill(null)).toBeNull()
  })
  it('plum is the shared plum, not grey', () => {
    expect(BOX_COLORS.neutral).not.toBe(BOX_COLORS.meetings)
    expect(MEETING_GREYS).not.toContain(BOX_COLORS.neutral)
  })
  it('a county from its governments is publishable only if every read government is', () => {
    const ok = r({ for: 3, publishable: true })
    const low = r({ for: 1, publishable: false, publishReason: 'below_floor' })
    expect(sumReadings([ok, ok]).publishable).toBe(true)
    expect(sumReadings([ok, low]).publishable).toBe(false)
    expect(sumReadings([]).publishable).toBe(false)
  })
  it('maps an API area row', () => {
    const a = areaReading({ area_level: 'county', area_id: '01001', axis: 'public', meetings_read: 6, meetings_enough_evidence: 6, for_meetings: 4, against_meetings: 1, split_meetings: 1, silent_meetings: 0, publishable: true })
    expect(readingFill(a)).toBe('for')
  })
})

describe('thin sides: 2 to 4 meetings, all on one side, drawn light (#2070)', () => {
  it('shows a side, marked thin, when every meeting with a position took it', () => {
    expect(readingFill(r({ for: 2, silent: 120 }))).toBe('for')
    expect(readingThin(r({ for: 2, silent: 120 }))).toBe(true)
    expect(readingFill(r({ against: 4 }))).toBe('against')
    expect(readingThin(r({ against: 4 }))).toBe(true)
  })
  it('one meeting shows its side light (#2141); any opposition or a split stays plum', () => {
    expect(readingFill(r({ for: 1, silent: 40 }))).toBe('for')
    expect(readingThin(r({ for: 1, silent: 40 }))).toBe(true)
    expect(readingFill(r({ for: 3, against: 1 }))).toBe('neutral')
    expect(readingFill(r({ against: 2, split: 1 }))).toBe('neutral')
    expect(readingThin(r({ for: 3, against: 1 }))).toBe(false)
  })
  it('is full colour, not thin, from 5 meetings with a position', () => {
    expect(readingThin(r({ for: 5 }))).toBe(false)
    expect(readingThin(r({ for: 4, against: 1 }))).toBe(false)
  })
  it('below the floor: light where one-sided, no side where not validated or no reading', () => {
    expect(readingFill(r({ against: 3, publishable: false, publishReason: 'below_floor' }))).toBe('against')
    expect(readingFill(r({ against: 3, publishable: false, publishReason: 'not_validated' }))).toBe('neutral')
    expect(readingThin(r({ against: 3, publishable: false, publishReason: 'not_validated' }))).toBe(false)
  })
  it('a small sample is drawn lighter, and each key says so in one row (#2141)', () => {
    expect(readingColor('for', true)).not.toBe(BOX_COLORS.for)
    expect(readingColor('against', true)).not.toBe(BOX_COLORS.against)
    expect(readingColor('neutral', true)).toBe(BOX_COLORS.neutral)
    expect(topicReadingKey().filter((k) => k.key === 'lighter')).toHaveLength(1)
    expect(countyReadingKey().filter((k) => k.key === 'lighter')).toHaveLength(1)
  })
})

describe('readingLine', () => {
  it('says not checked yet where the side is not validated', () => {
    expect(readingLine(r({ publishable: false, publishReason: 'not_validated' }), 'council')).toMatch(/not checked yet/)
  })
  it('states only real counts and is null with none read', () => {
    expect(readingLine(r({ read: 0 }), 'public')).toBeNull()
    expect(readingLine(r({ read: 5, for: 3, against: 1, split: 1 }), 'public')).toBe(
      '5 meetings read for the public’s position: mostly for in 3 · mostly against in 1 · split in 1.',
    )
  })
  it('under All questions names the colours in the legend’s words, never "for" (#2944)', () => {
    expect(readingLine(r({ read: 7, for: 6 }), 'public', { red: 'backed buying', teal: 'backed limits' })).toBe(
      '7 meetings read for the public’s position: mostly backed limits in 6.',
    )
  })
  it('says "voting officials’ position", never "officials’s" (#2906)', () => {
    const line = readingLine(r({ read: 5, for: 3, against: 2 }), 'council')!
    expect(line).toMatch(/^5 meetings read for the voting officials’ position:/)
    expect(line).not.toMatch(/officials’s/)
  })
})

describe('one key for the national, state and county maps (#2016)', () => {
  const entries = (k: ReturnType<typeof topicReadingKey>) => k.map((i) => ({ key: i.key, label: i.label, color: i.color }))
  it('has the same entries, in the same order, with the shared colours', () => {
    const national = topicReadingKey({ notChecked: false, neutral: 'include' })
    const state = topicReadingKey({ notChecked: false, neutral: 'include' })
    const county = topicReadingKey({ notChecked: false, neutral: 'include' })
    expect(entries(state)).toEqual(entries(national))
    expect(entries(county)).toEqual(entries(national))
    expect(entries(national).map((e) => e.key)).toEqual(['for', 'against', 'lighter', 'neutral', 'unknown', 'meetings', 'empty'])
    // the owner's words (#2038), in the owner's order: against, for, no side, ... didn't come up
    expect(entries(national).map((e) => e.label).filter((l) => l !== READING_WORDS.unread)).toEqual(['Spoke for', 'Spoke against', READING_WORDS.lighter, 'Spoke, no side', 'Unknown', 'We record meetings here; this didn’t come up'])
    const byKey = Object.fromEntries(national.map((i) => [i.key, i]))
    expect(byKey.for!.color).toBe(BOX_COLORS.for)
    expect(byKey.against!.color).toBe(BOX_COLORS.against)
    expect(byKey.neutral!.color).toBe(BOX_COLORS.neutral)
    expect(byKey.meetings!.ramp).toBe(MEETING_GREYS)
    expect(byKey.neutral!.label).toBe(READING_WORDS.neutral)
  })
  it('always has the grey "Unknown" entry, in the same place on every key (#2470)', () => {
    for (const o of [{}, { neutral: 'include' as const }, { notChecked: true }, { divergence: 'exclude' as const }]) {
      const k = topicReadingKey(o)
      const u = k.find((i) => i.key === 'unknown')!
      expect(u.label).toBe('Unknown')
      expect(u.color).toBe(BOX_COLORS.meetings)
      expect(k.findIndex((i) => i.key === 'unknown')).toBeLessThan(k.findIndex((i) => i.key === 'meetings'))
    }
  })
  it('has a key entry for every fill colour the map can draw, neutral grey included (#2470)', () => {
    const drawn = new Set(topicReadingKey({ neutral: 'include', notChecked: true }).map((i) => (i.color ?? '').toLowerCase()))
    for (const [name, colour] of Object.entries(BOX_COLORS)) expect(drawn.has(colour.toLowerCase()), `BOX_COLORS.${name} ${colour}`).toBe(true)
    for (const g of MEETING_GREYS) expect(topicReadingKey().find((i) => i.key === 'meetings')!.ramp).toContain(g)
  })
  it('drops "Spoke, no side" and words the grey for it while neutral is excluded, the default (#2042)', () => {
    expect(DEFAULT_NEUTRAL).toBe('exclude')
    const ex = topicReadingKey({ notChecked: false })
    // #2275: no light lean entries
    expect(ex.map((i) => i.key)).toEqual(['for', 'against', 'lighter', 'unknown', 'meetings', 'empty'])
    expect(ex.find((i) => i.key === 'meetings')!.label).toBe(READING_WORDS.unreadOrNoSide)
    const inc = topicReadingKey({ notChecked: false, neutral: 'include' })
    expect(inc.map((i) => i.key)).toEqual(['for', 'against', 'lighter', 'neutral', 'unknown', 'meetings', 'empty'])
    expect(inc.find((i) => i.key === 'meetings')!.label).toBe(READING_WORDS.unread)
    // both greys stay: the ramp and the "didn't come up" colour
    expect(ex.map((i) => i.key)).toEqual(expect.arrayContaining(['meetings', 'empty']))
  })
  it('shownFill: read-but-no-side is grey (null) when excluded, plum when counted; sides and not-checked are unchanged', () => {
    const base = { read: 6, for: 1, against: 1, split: 4, silent: 0, publishable: true }
    expect(shownFill(base)).toBeNull()
    expect(shownFill(base, 'exclude')).toBeNull()
    expect(shownFill(base, 'include')).toBe('neutral')
    expect(shownFill({ ...base, for: 5, against: 0, split: 0 })).toBe('for')
    expect(shownFill({ ...base, for: 0, against: 5, split: 1 })).toBe('against')
    expect(shownFill({ ...base, publishable: false, publishReason: 'not_validated' })).toBe('neutral')
    expect(shownFill({ ...base, read: 0 })).toBeNull()
    // a thin one-sided area (2-4 meetings, all one side) keeps its light side while neutral is excluded (#2070 x #2042)
    const thin = { ...base, for: 0, against: 3, split: 0 }
    expect(shownFill(thin, 'exclude')).toBe('against')
    expect(readingThin(thin)).toBe(true)
  })
  it('adds the same "not checked yet" entry everywhere', () => {
    const k = topicReadingKey({ notChecked: true })
    expect(k.map((i) => i.key)).toContain('not-checked')
    expect(String(k.find((i) => i.key === 'not-checked')!.label)).toMatch(/not checked yet/i)
    // its own hatched treatment, never the plum of "Spoke, no side" (#2038)
    const nc = k.find((i) => i.key === 'not-checked')!
    expect(nc.shape).toBe('hatch')
    expect(nc.color).not.toBe(BOX_COLORS.neutral)
    expect(NOT_CHECKED.fill).toBe(`url(#${NOT_CHECKED.id})`)
  })
  it('is what each of the three maps builds its key from', () => {
    const src = (f: string) => readFileSync(join(__dirname, '..', f), 'utf8')
    expect(src('home/StoryStatesMap.tsx')).toMatch(/positionReading \? topicReadingKey\(\{ notChecked: positionReading\.notChecked, divergence: positionReading\.divergence, neutral: positionReading\.neutral, question: positionReading\.question, restrict, colourWords: positionReading\.colourWords, sideWords: positionReading\.sideWords \}\)/)
    // #2449: the two state-level county maps share the three-row key (For, Against, Neither).
    expect(src('stance/StoryCountyMap.tsx')).toMatch(/\.\.\.countyReadingKey\(\{ divergence:.*question: positionReading\?\.question, restrict/)
    expect(src('home/HomeShapeMap.tsx')).toMatch(/countyReadingKey\(\{ divergence: p\.positionReading\.divergence, question: p\.positionReading\.question, restrict, colourWords: p\.positionReading\.colourWords, sideWords: p\.positionReading\.sideWords \}\)/)
  })
  it('keys the county maps with For, Against, Lighter and Unknown (#2449, #2468, #2141)', () => {
    const k = countyReadingKey({ question: null, restrict: false })
    expect(k.map((i) => i.key)).toEqual(['for', 'against', 'lighter', 'unknown'])
    expect(k.find((i) => i.key === 'unknown')!.color).toBe(NEITHER_COLOR)
    expect(k.find((i) => i.key === 'unknown')!.label).toBe('Unknown')
    expect(k.find((i) => i.key === 'for')!.color).toBe(readingColor('for', false, false))
    expect(countyReadingKey({ divergence: 'exclude' }).map((i) => i.key)).toEqual(['for', 'against', 'lighter', 'unknown', 'divergence'])
    // restrict flips for/against colours, never the grey
    expect(countyReadingKey({ restrict: true }).find((i) => i.key === 'for')!.color).toBe(readingColor('for', false, true))
  })
  it('drops the Lighter row for a map that never draws it (#3014)', () => {
    expect(countyReadingKey({ lighter: false }).map((i) => i.key)).toEqual(['for', 'against', 'unknown'])
    expect(countyReadingKey({ divergence: 'exclude', lighter: false }).map((i) => i.key)).toEqual(['for', 'against', 'unknown', 'divergence'])
    // The story county map fills a side with countyShade (never the lighter colour), so both of its keys pass lighter: false.
    const calls = readFileSync(join(__dirname, '..', 'stance/StoryCountyMap.tsx'), 'utf8').match(/countyReadingKey\(\{[^)]*\}\)/g) ?? []
    expect(calls).toHaveLength(2)
    for (const call of calls) expect(call).toContain('lighter: false')
  })
})

describe('topicStanceForMap on a v4 reading', () => {
  const map = (by: Partial<TopicStanceMap['by_state'][number]>[]): TopicStanceMap => ({
    topic_id: 1,
    available: true,
    reading: 'v4',
    by_state: by.map((b) => ({ state_code: 'AL', state: 'Alabama', meetings: 10, lean_meetings: 0, public_against_meetings: 0, public_for_meetings: 0, no_side_meetings: 0, disagreement_meetings: 0, ...b })),
  })
  it('fills teal only where publishable, plum where read but not, and omits unread states', () => {
    const out = topicStanceForMap(
      map([
        { state_code: 'AL', lean_meetings: 6, public_for_meetings: 5, public_against_meetings: 1, publishable: true },
        { state_code: 'GA', lean_meetings: 2, public_for_meetings: 2, publishable: false, publish_reason: 'below_floor' },
        { state_code: 'TX', lean_meetings: 0, publishable: false, publish_reason: 'no_reading' },
      ]),
    )!
    // #2141: GA is below the floor, but both meetings that took a side were for, so it shows "for", light
    expect(out.map((s) => [s.state_code, s.readingFill, s.readingThin])).toEqual([['AL', 'for', false], ['GA', 'for', true]])
    expect(out[1]!.speakers_for).toBe(0)
    expect(out[1]!.readingNote).toMatch(/2 meetings read/)
    const inc = topicStanceForMap(
      map([
        { state_code: 'AL', lean_meetings: 6, public_for_meetings: 5, public_against_meetings: 1, publishable: true },
        { state_code: 'GA', lean_meetings: 2, public_for_meetings: 2, publishable: false, publish_reason: 'below_floor' },
      ]),
      'public',
      { compare: 'all', neutral: 'include' },
    )!
    expect(inc.map((s) => [s.state_code, s.readingFill])).toEqual([['AL', 'for'], ['GA', 'for']])
  })
})

describe('the Compare menu in the URL (#2038)', () => {
  const sp = (q: string) => new URLSearchParams(q)
  it('reads compare and neutral, defaulting to public comments with neutral excluded (#2123)', () => {
    expect(parseCompare(sp(''))).toEqual({ compare: 'public', neutral: 'exclude' })
    expect(parseCompare(sp('compare=divergence&neutral=include'))).toEqual({ compare: 'divergence', neutral: 'include' })
    expect(parseCompare(sp('compare=nonsense&neutral=maybe'))).toEqual({ compare: 'public', neutral: 'exclude' })
  })
  it('maps the old ?side= links', () => {
    expect(parseCompare(sp('side=public')).compare).toBe('public')
    expect(parseCompare(sp('side=council')).compare).toBe('officials')
    expect(parseCompare(sp('side=officials')).compare).toBe('officials')
    expect(parseCompare(sp('side=all')).compare).toBe('all')
    expect(parseCompare(sp('side=public&compare=divergence')).compare).toBe('divergence')
  })
  it('writes the choice, drops side, and leaves defaults out', () => {
    expect(writeCompare(sp('side=council&state=VA'), { compare: 'officials', neutral: 'exclude' }).toString()).toBe('state=VA&compare=officials')
    // neutral=include is written in every mode now (#2042); neutral=exclude (the default) is left out
    expect(writeCompare(sp('compare=divergence&neutral=include'), { compare: 'public', neutral: 'include' }).toString()).toBe('neutral=include')
    expect(writeCompare(sp('neutral=include'), { compare: 'all', neutral: 'exclude' }).toString()).toBe('compare=all')
    expect(writeCompare(sp(''), { compare: 'divergence', neutral: 'include' }).toString()).toBe('compare=divergence&neutral=include')
  })
  it('reads the data for the matching side, so the label and the data move together', () => {
    expect(compareSide('all')).toBe('all')
    expect(compareSide('public')).toBe('public')
    expect(compareSide('officials')).toBe('council')
    expect(compareSide('divergence')).toBe('public')
    for (const c of ['all', 'public', 'officials', 'divergence'] as const) {
      expect(compareScopeLabel({ compare: c, neutral: 'exclude' }).length).toBeGreaterThan(0)
    }
    expect(COMPARE_WORDS.divergence).toBe('Public vs. Voting Officials (Divergence)')
    expect(compareScopeLabel({ compare: 'divergence', neutral: 'include' })).toMatch(/no-side places in plum/)
    expect(compareScopeLabel({ compare: 'divergence', neutral: 'exclude' })).toMatch(/no-side places grey/)
  })
})

describe('divergence helpers (#2038)', () => {
  const side = (majority: 'for' | 'against' | null, pct: number | null) => ({ positioned_meetings: 10, for_meetings: 0, against_meetings: 0, neutral_meetings: 0, majority, majority_pct: pct, publishable: true })
  const area = (id: string, divergence: boolean, o: Partial<DivergenceArea> = {}): DivergenceArea => ({
    area_level: 'state', area_id: id, public: side('against', 82), officials: side('for', 71), officials_validated: true, meetings: 38, divergence, divergence_reason: divergence ? 'divergent' : 'same_side', ...o,
  })
  const div = (areas: DivergenceArea[], validated = true): TopicDivergence => ({ topic_id: 1, neutral: 'exclude', position_floor: 5, officials_validated: validated, available: true, areas })
  it('writes the hover note from the real percentages and meetings, only for a divergent area', () => {
    expect(divergenceNote(area('VA', true))).toBe('Public: 82% Against · Officials: 71% For (DIVERGENCE) · 38 meetings')
    expect(divergenceNote(area('VA', false))).toBeNull()
    expect(divergenceNote(area('VA', true, { meetings: 1 }))).toMatch(/· 1 meeting$/)
    expect(divergenceNote(area('VA', true, { officials: side(null, null) }))).toBeNull()
    expect(divergenceNote(null)).toBeNull()
  })
  it('lists divergent areas by level', () => {
    const d = div([area('VA', true), area('AL', false), area('51001', true, { area_level: 'county' })])
    expect([...divergentAreas(d, 'state').keys()]).toEqual(['VA'])
    expect([...divergentAreas(d, 'county').keys()]).toEqual(['51001'])
    expect(divergentAreas(null, 'state').size).toBe(0)
  })
  it('shows "not checked yet" in divergence until the officials axis is validated, and never otherwise', () => {
    const read = r({ for: 5, publishable: true })
    expect(readingFill(compareReading(read, 'divergence', false))).toBe('neutral')
    expect(compareReading(read, 'divergence', false).publishReason).toBe('not_validated')
    expect(readingFill(compareReading(read, 'divergence', true))).toBe('for')
    expect(readingFill(compareReading(read, 'public', false))).toBe('for')
    expect(compareReading(r({ read: 0 }), 'divergence', false).publishReason).toBeUndefined()
  })
  it('adds the highlight entry to the one key only in divergence, in the owner’s words', () => {
    expect(topicReadingKey({}).map((i) => i.key)).not.toContain('divergence')
    const k = topicReadingKey({ divergence: 'exclude' })
    expect(k[k.length - 1]).toMatchObject({ key: 'divergence', color: DIVERGENCE_COLORS.stroke, label: 'Highlighted: Significant divergence (Public vs. Officials, no-side places grey)' })
    expect(String(topicReadingKey({ divergence: 'include' }).slice(-1)[0]!.label)).toMatch(/no-side places in plum/)
  })
  it('the stance map carries the divergent flag and note per state, and nothing before validation', () => {
    const map: TopicStanceMap = {
      topic_id: 1, available: true, reading: 'v4',
      by_state: [{ state_code: 'VA', state: 'Virginia', meetings: 40, lean_meetings: 12, public_against_meetings: 9, public_for_meetings: 2, no_side_meetings: 1, disagreement_meetings: 0, publishable: true }],
    }
    const on = topicStanceForMap(map, 'public', { compare: 'divergence', divergence: div([area('VA', true)]) })!
    expect(on[0]).toMatchObject({ readingFill: 'against', readingDivergent: true })
    expect(on[0]!.readingNote).toContain('(DIVERGENCE)')
    const off = topicStanceForMap(map, 'public', { compare: 'divergence', divergence: div([area('VA', false, { officials_validated: false })], false) })!
    expect(off[0]).toMatchObject({ readingFill: 'neutral', readingDivergent: false, readingNotChecked: true })
  })
})

describe('every read state is drawn in every compare mode (#2038)', () => {
  const map: TopicStanceMap = {
    topic_id: 1, available: true, reading: 'v4',
    by_state: ['VA', 'TX', 'LA', 'AL'].map((c) => ({ state_code: c, state: c, meetings: 40, lean_meetings: 12, public_against_meetings: 2, public_for_meetings: 8, no_side_meetings: 1, disagreement_meetings: 0, publishable: true })),
  }
  const only = (ids: string[]): TopicDivergence => ({
    topic_id: 1, neutral: 'exclude', position_floor: 5, officials_validated: false, available: true,
    areas: ids.map((id) => ({ area_level: 'state' as const, area_id: id, public: { positioned_meetings: 0, for_meetings: 0, against_meetings: 0, neutral_meetings: 0, majority: null, majority_pct: null, publishable: true }, officials: { positioned_meetings: 0, for_meetings: 0, against_meetings: 0, neutral_meetings: 0, majority: null, majority_pct: null, publishable: false }, officials_validated: false, meetings: 0, divergence: false, divergence_reason: 'officials_not_validated' })),
  })
  it('keeps a state the divergence response does not list, and a response that is missing or empty', () => {
    for (const d of [only(['VA']), only([]), null]) {
      const out = topicStanceForMap(map, 'public', { compare: 'divergence', divergence: d })!
      expect(out.map((s) => s.state_code).sort()).toEqual(['AL', 'LA', 'TX', 'VA'])
      expect(out.every((s) => s.readingNotChecked)).toBe(true)
    }
    for (const compare of ['all', 'public', 'officials'] as const) {
      expect(topicStanceForMap(map, 'public', { compare, divergence: only([]) })!).toHaveLength(4)
    }
  })
  it('All comments reads the public alone until the officials are validated', () => {
    expect(effectiveSide('all', false)).toBe('public')
    expect(effectiveSide('all', true)).toBe('all')
    expect(effectiveSide('officials', false)).toBe('council')
    expect(effectiveSide('divergence', true)).toBe('public')
  })
})

describe('proportional squares and the restrict flip (#2134)', () => {
  it('splits 6 for / 4 against over 50 squares as 30 / 20', () => {
    expect(readingSquareSplit(r({ read: 10, for: 6, against: 4 }), 'exclude', 50)).toEqual({ for: 30, against: 20, neutral: 0 })
  })
  it('is deterministic and always sums to the squares', () => {
    const a = r({ read: 7, for: 3, against: 4 })
    expect(readingSquareSplit(a, 'exclude', 13)).toEqual(readingSquareSplit(a, 'exclude', 13))
    const s = readingSquareSplit(a, 'exclude', 13)!
    expect(s.for + s.against + s.neutral).toBe(13)
  })
  it('gives a small side at least one square', () => {
    const s = readingSquareSplit(r({ read: 41, for: 40, against: 1 }), 'exclude', 20)!
    expect(s.against).toBeGreaterThanOrEqual(1)
  })
  it('splits neutral only when neutral is shown', () => {
    const a = r({ read: 20, for: 12, against: 4, split: 4 })
    expect(readingSquareSplit(a, 'exclude', 40)).toEqual({ for: 30, against: 10, neutral: 0 })
    expect(readingSquareSplit(a, 'include', 40)).toEqual({ for: 24, against: 8, neutral: 8 })
  })
  it('keeps a thin area (2 to 4 meetings, one side) light and whole, not split', () => {
    expect(readingSquareSplit(r({ read: 3, for: 3 }), 'exclude', 50)).toBeNull()
  })
  it('leaves non-publishable and unread areas as they are (grey)', () => {
    expect(readingSquareSplit(r({ for: 6, against: 4, publishable: false }), 'exclude', 50)).toBeNull()
    expect(readingSquareSplit(r({ read: 0 }), 'exclude', 50)).toBeNull()
    expect(readingSquareSplit(null, 'exclude', 50)).toBeNull()
  })
  it('swaps the swatches, not the words, for a restrict question', () => {
    const plain = topicReadingKey({ question: 'clear or close a specific encampment' })
    const flipped = topicReadingKey({ question: 'clear or close a specific encampment', restrict: true })
    const get = (k: ReturnType<typeof topicReadingKey>, key: string) => k.find((i) => i.key === key)!
    // #2518: the question is in the Question control, so the swatches say only For / Against.
    expect(get(flipped, 'for').label).toBe('For')
    expect(String(get(flipped, 'against').label)).toContain('green is always the side that protects residents')
    expect(get(flipped, 'for').color).toBe(get(plain, 'against').color)
    expect(get(flipped, 'against').color).toBe(get(plain, 'for').color)
    expect(readingColor('for', false, true)).toBe(BOX_COLORS.against)
    expect(readingColor('against', true, true)).toBe(readingColor('for', true))
  })
})

describe('teal first, and the restrict note lives in the key (#2497, #2465, #2134)', () => {
  it('lists teal first: for, or against on a restrict question, with the note on the teal row', () => {
    expect(topicReadingKey({ question: 'buy plate readers' }).map((i) => i.key).slice(0, 2)).toEqual(['for', 'against'])
    const r = topicReadingKey({ question: 'buy plate readers', restrict: true })
    expect(r.map((i) => i.key).slice(0, 2)).toEqual(['against', 'for'])
    expect(String(r[0]!.label)).toContain('green is always the side that protects residents')
  })
})

describe('the Survey option (#3112)', () => {
  const sp = (q: string) => new URLSearchParams(q)
  it('?compare=survey is carried by parse and write, and named Survey', () => {
    expect(parseCompare(sp('compare=survey'))).toEqual({ compare: 'survey', neutral: 'exclude' })
    expect(writeCompare(new URLSearchParams(), { compare: 'survey', neutral: 'exclude' }).get('compare')).toBe('survey')
    expect(COMPARE_WORDS.survey).toBe('Survey')
    expect(compareScopeLabel({ compare: 'survey', neutral: 'exclude' })).toMatch(/^Survey/)
  })
  it('a survey link on a topic with no measure falls back to the default view; with one it stays; while waiting it is kept', () => {
    const asked = { compare: 'survey' as const, neutral: 'exclude' as const }
    expect(resolveCompare(asked, { available: false, pending: false }).compare).toBe('public')
    expect(resolveCompare(asked, { available: true, pending: false }).compare).toBe('survey')
    expect(resolveCompare(asked, { available: false, pending: true }).compare).toBe('survey')
    expect(resolveCompare({ compare: 'officials', neutral: 'include' }, { available: false, pending: false })).toEqual({ compare: 'officials', neutral: 'include' })
  })
})

describe('readingDivided (#3346: the map uses the headline 20% line)', () => {
  it('a 14 to 1 area is not divided; a 5 to 1 with 3 both-ways meetings is', async () => {
    const { readingDivided } = await import('./readingKey')
    expect(readingDivided({ for: 14, against: 1, split: 0 })).toBe(false)
    expect(readingDivided({ for: 1, against: 5, split: 3 })).toBe(true)
    expect(readingDivided({ for: 4, against: 1, split: 0 })).toBe(false) // exactly 20%: not Divided since 30% (#3747)
    expect(readingDivided({ for: 7, against: 3, split: 0 })).toBe(true)
    expect(readingDivided({ for: 0, against: 0, split: 2 })).toBe(true)
    expect(readingDivided({ for: 6, against: 0, split: 0 })).toBe(false)
    expect(readingDivided({ for: 0, against: 0, split: 0 })).toBe(false)
  })
})

describe('readingDivided counts residents, not meetings (#3747)', () => {
  it('1 for and 14 against is not divided; 3 and 12 (exactly 20%) is; 0 and 0 is not', async () => {
    const { readingDivided, disagreementShare } = await import('./readingKey')
    // Texas: meetings for 0, against 2, both 1 would be Divided by meetings (1 of 3), but it is 1 of 15 residents
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: 1, peopleAgainst: 14 })).toBe(false)
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: 3, peopleAgainst: 12 })).toBe(false) // 20% is no longer Divided (30%, owner 2026-12-15)
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: 3, peopleAgainst: 7 })).toBe(true) // exactly 30%
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: 2, peopleAgainst: 7 })).toBe(false) // 22%
    expect(readingDivided({ for: 1, against: 1, split: 0 })).toBe(true) // Kentucky by meetings fallback
    expect(readingDivided({ for: 7, against: 3, split: 0 })).toBe(true)
    expect(readingDivided({ for: 8, against: 2, split: 0 })).toBe(false)
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: 0, peopleAgainst: 0 })).toBe(true) // sum 0: meetings
    expect(readingDivided({ for: 0, against: 0, split: 0, peopleFor: 0, peopleAgainst: 0 })).toBe(false)
    expect(disagreementShare({ for: 0, against: 2, split: 1, peopleFor: 1, peopleAgainst: 14 })).toMatchObject({ basis: 'residents', smaller: 1, sided: 15 })
  })
  it('falls back to the meetings where the people counts are missing (an old response)', async () => {
    const { readingDivided } = await import('./readingKey')
    expect(readingDivided({ for: 0, against: 2, split: 1 })).toBe(true)
    expect(readingDivided({ for: 0, against: 2, split: 1, peopleFor: null, peopleAgainst: 14 })).toBe(true)
    expect(readingDivided({ for: 14, against: 1, split: 0, peopleFor: undefined, peopleAgainst: undefined })).toBe(false)
  })
  it('takes the side from the residents where meetings alone give none (North Dakota 0/0/1, 1 for 14 against)', () => {
    expect(readingFill(r({ read: 3, for: 0, against: 0, split: 1, peopleFor: 1, peopleAgainst: 14 }))).toBe('against')
    expect(readingThin(r({ read: 3, for: 0, against: 0, split: 1, peopleFor: 1, peopleAgainst: 14 }))).toBe(true)
    // Wisconsin 0/0/2, 2 for and 11 against
    expect(readingFill(r({ read: 3, for: 0, against: 0, split: 2, peopleFor: 2, peopleAgainst: 11 }))).toBe('against')
    // a tie of residents, or no people counts, keeps plum
    expect(readingFill(r({ for: 0, against: 0, split: 2, peopleFor: 3, peopleAgainst: 3 }))).toBe('neutral')
    expect(readingFill(r({ for: 0, against: 0, split: 2 }))).toBe('neutral')
  })
})

describe('Divided needs 5 residents (#3747)', () => {
  it('1 and 1 is too few to call (no side); 2 and 3 is Divided; 1 and 3 keeps the larger side light', async () => {
    const { readingDivided } = await import('./readingKey')
    expect(readingDivided({ for: 1, against: 1, split: 0, peopleFor: 1, peopleAgainst: 1 })).toBe(false)
    expect(readingFill(r({ read: 2, for: 1, against: 1, peopleFor: 1, peopleAgainst: 1 }))).toBe('neutral')
    expect(readingDivided({ for: 1, against: 2, split: 0, peopleFor: 2, peopleAgainst: 3 })).toBe(true)
    expect(readingDivided({ for: 0, against: 2, split: 0, peopleFor: 1, peopleAgainst: 3 })).toBe(false)
    const utah = r({ read: 2, for: 0, against: 2, peopleFor: 1, peopleAgainst: 3 })
    expect(readingFill(utah)).toBe('against')
    expect(readingThin(utah)).toBe(true)
    // the meetings fallback keeps the 30% line and has no 5-resident minimum
    expect(readingDivided({ for: 1, against: 1, split: 0 })).toBe(true)
  })
})

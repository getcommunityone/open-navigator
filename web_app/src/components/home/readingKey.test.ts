import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { BOX_COLORS, MEETING_GREYS } from './storyColors'
import { COMPARE_WORDS, shownFill, DEFAULT_NEUTRAL, DIVERGENCE_COLORS, NOT_CHECKED, effectiveSide, READING_WORDS, areaReading, compareReading, compareScopeLabel, compareSide, divergenceNote, divergentAreas, parseCompare, writeCompare, readingFill, readingLine, sumReadings, topicReadingKey, type AreaReading, readingColor, readingThin, readingSingle, readingKind, isReadNoSide, NO_SIDE_GREY, SINGLE_TINT, LEAN_TINT, LEAN_FLOOR, positionSummaryLine, type ReadingKind } from './readingKey'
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
  it('never implies a side when not validated; a below-floor area shows only a thin one-sided side', () => {
    expect(readingFill(r({ for: 3, publishable: false, publishReason: 'not_validated' }))).toBe('neutral')
    expect(readingFill(r({ for: 3, against: 1, publishable: false, publishReason: 'below_floor' }))).toBe('neutral')
    expect(readingFill(r({ for: 6, publishable: false, publishReason: 'below_floor' }))).toBe('neutral')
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

describe('thin sides: 1 to 4 meetings, all on one side, drawn light (#2070, #2141)', () => {
  const below = { publishable: false, publishReason: 'below_floor' as const }
  it('LEAN_FLOOR is one meeting', () => {
    expect(LEAN_FLOOR).toBe(1)
  })
  it('0 meetings with a position: no side, not thin', () => {
    expect(readingFill(r({ silent: 5 }))).toBe('neutral')
    expect(readingThin(r({ silent: 5 }))).toBe(false)
    expect(readingKind(r({ silent: 5 }))).toBe('no-side')
  })
  it('1 meeting, one side: that side, thin and single, publishable or below_floor', () => {
    for (const extra of [{}, below]) {
      const a = r({ for: 1, silent: 40, ...extra })
      expect(readingFill(a)).toBe('for')
      expect(readingThin(a)).toBe(true)
      expect(readingSingle(a)).toBe(true)
      expect(readingKind(a)).toBe('single-for')
    }
    expect(readingKind(r({ against: 1, ...below }))).toBe('single-against')
  })
  it('2 to 4 meetings, one side: thin, not single', () => {
    for (const extra of [{}, below]) {
      expect(readingFill(r({ against: 4, ...extra }))).toBe('against')
      expect(readingThin(r({ against: 4, ...extra }))).toBe(true)
      expect(readingSingle(r({ against: 2, ...extra }))).toBe(false)
    }
    expect(readingKind(r({ for: 2, silent: 120 }))).toBe('thin-for')
  })
  it('mixed sides below 5 stay no side', () => {
    expect(readingFill(r({ for: 3, against: 1 }))).toBe('neutral')
    expect(readingFill(r({ against: 2, split: 1 }))).toBe('neutral')
    expect(readingFill(r({ for: 1, split: 1, ...below }))).toBe('neutral')
    expect(readingThin(r({ for: 3, against: 1 }))).toBe(false)
  })
  it('5 or more is full colour only where publishable; below_floor stays no side', () => {
    expect(readingThin(r({ for: 5 }))).toBe(false)
    expect(readingKind(r({ for: 4, against: 1 }))).toBe('for')
    expect(readingFill(r({ for: 6, ...below }))).toBe('neutral')
  })
  it('not validated is "not checked", never a side, even with one meeting', () => {
    const nv = r({ for: 1, publishable: false, publishReason: 'not_validated' })
    expect(readingFill(nv)).toBe('neutral')
    expect(readingThin(nv)).toBe(false)
    expect(readingKind(nv)).toBe('not-checked')
    expect(shownFill(nv)).toBe('neutral')
  })
  it('the Alabama officials map: five counties with one meeting each take a side, no grey', () => {
    for (const [f, ag, sp, kind] of [[1, 0, 0, 'single-for'], [0, 1, 0, 'single-against'], [0, 0, 1, 'no-side']] as const) {
      expect(readingKind(r({ read: 3, for: f, against: ag, split: sp, publishable: false, publishReason: 'below_floor' }))).toBe(kind)
    }
  })
  it('the colours: single is lighter than thin, both differ from the side colour and from the no-side grey', () => {
    expect(SINGLE_TINT).toBeGreaterThan(LEAN_TINT)
    expect(readingColor('for', true)).not.toBe(BOX_COLORS.for)
    expect(readingColor('for', true, true)).not.toBe(readingColor('for', true))
    expect(readingColor('against', true, true)).not.toBe(NO_SIDE_GREY)
    expect(readingColor('neutral', true)).toBe(BOX_COLORS.neutral)
    expect(MEETING_GREYS as readonly string[]).not.toContain(NO_SIDE_GREY)
    expect(isReadNoSide(r({ silent: 5 }))).toBe(true)
    expect(isReadNoSide(r({ silent: 5 }), 'include')).toBe(false)
    expect(isReadNoSide(r({ read: 0 }))).toBe(false)
  })
})

describe('positionSummaryLine: real counts under the map (#2141)', () => {
  it('names the counts when thin', () => {
    expect(positionSummaryLine(r({ read: 45, for: 2, against: 2, split: 1, publishable: false, publishReason: 'below_floor' }), 'council', 'Alabama')).toBe(
      'Officials took a side in 5 of 45 meetings read in Alabama: 2 for, 2 against, 1 both.',
    )
    expect(positionSummaryLine(r({ read: 3, silent: 3 }), 'public', 'Alabama')).toBe('No one took a side in the 3 meetings read in Alabama.')
    expect(positionSummaryLine(r({ read: 0 }), 'public', 'Alabama')).toBeNull()
  })
  it('a thin side says how few meetings it rests on', () => {
    expect(readingLine(r({ read: 4, against: 1, silent: 3, publishable: false, publishReason: 'below_floor' }), 'council')).toMatch(/Shown light: only 1 meeting took a side/)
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
})

describe('one key for the national, state and county maps (#2016)', () => {
  const entries = (k: ReturnType<typeof topicReadingKey>) => k.map((i) => ({ key: i.key, label: i.label, color: i.color }))
  it('has the same entries, in the same order, with the shared colours', () => {
    const national = topicReadingKey({ notChecked: false, neutral: 'include' })
    expect(entries(topicReadingKey({ notChecked: false, neutral: 'include' }))).toEqual(entries(national))
    expect(entries(national).map((e) => e.key)).toEqual(['against', 'for', 'thin-against', 'thin-for', 'single-against', 'single-for', 'neutral', 'meetings', 'empty'])
    expect(entries(national).map((e) => e.label)).toEqual([
      'Spoke against',
      'Spoke for',
      '2–4 meetings took a side, all against',
      '2–4 meetings took a side, all for',
      '1 meeting took a side: against',
      '1 meeting took a side: for',
      'Spoke, no side',
      READING_WORDS.unread,
      'We record meetings here; this didn’t come up',
    ])
    const byKey = Object.fromEntries(national.map((i) => [i.key, i]))
    expect(byKey.for!.color).toBe(BOX_COLORS.for)
    expect(byKey.against!.color).toBe(BOX_COLORS.against)
    expect(byKey.neutral!.color).toBe(BOX_COLORS.neutral)
    expect(byKey.meetings!.ramp).toBe(MEETING_GREYS)
  })
  it('names the question in the thin entries', () => {
    const k = Object.fromEntries(topicReadingKey({ question: 'adopt a limit' }).map((i) => [i.key, i.label]))
    expect(k['single-against']).toBe('1 meeting took a side: against: adopt a limit')
    expect(k['thin-for']).toBe('2–4 meetings took a side, all for: adopt a limit')
  })
  it('splits "read; no one took a side" from "not read yet", and the merged caption is gone', () => {
    expect(DEFAULT_NEUTRAL).toBe('exclude')
    const ex = topicReadingKey({ notChecked: false })
    expect(ex.find((i) => i.key === 'no-side')!.label).toBe('Read; no one took a side')
    expect(ex.find((i) => i.key === 'no-side')!.color).toBe(NO_SIDE_GREY)
    expect(ex.find((i) => i.key === 'meetings')!.label).toBe('Came up; not read yet (darker = more meetings)')
    expect(ex.find((i) => i.key === 'no-side')!.shape).toBeUndefined()
    // plum "Spoke, no side" replaces the flat grey when neutral is counted
    const inc = topicReadingKey({ notChecked: false, neutral: 'include' })
    expect(inc.map((i) => i.key)).toContain('neutral')
    expect(inc.map((i) => i.key)).not.toContain('no-side')
    expect(JSON.stringify([ex, inc])).not.toMatch(/or no clear side/)
    expect('unreadOrNoSide' in READING_WORDS).toBe(false)
  })
  it('lists only the entries the map draws', () => {
    const present = new Set<ReadingKind>(['single-for', 'single-against', 'no-side'])
    const k = topicReadingKey({ present })
    expect(k.map((i) => i.key)).toEqual(['single-against', 'single-for', 'no-side', 'empty'])
    expect(topicReadingKey({ present: new Set<ReadingKind>(['unread']) }).map((i) => i.key)).toEqual(['meetings', 'empty'])
    expect(topicReadingKey({ present: new Set<ReadingKind>(['for', 'against']), neutral: 'include' }).map((i) => i.key)).toEqual(['against', 'for', 'empty'])
  })
  it('no source file still uses the merged caption', () => {
    const walk = (d: string): string[] => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]))
    const hits = walk(join(__dirname, '..', '..')).filter((f) => /\.(ts|tsx)$/.test(f) && !f.endsWith('readingKey.test.ts') && /unreadOrNoSide|or no clear side/.test(readFileSync(f, 'utf8')))
    expect(hits).toEqual([])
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
    // a thin one-sided area (1-4 meetings, all one side) keeps its light side while neutral is excluded (#2070 x #2042)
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
    expect(src('home/StoryStatesMap.tsx')).toMatch(/positionReading \? topicReadingKey\(\{ notChecked: positionReading\.notChecked, divergence: positionReading\.divergence, neutral: positionReading\.neutral, question: positionReading\.question, present: drawnKinds \}\)/)
    expect(src('stance/StoryCountyMap.tsx')).toMatch(/\.\.\.topicReadingKey\(\{ notChecked, divergence:.*neutral: positionReading\?\.neutral, question: positionReading\?\.question, present: drawnKinds/)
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
        { state_code: 'GA', lean_meetings: 2, public_for_meetings: 1, public_against_meetings: 1, publishable: false, publish_reason: 'below_floor' },
        { state_code: 'TX', lean_meetings: 0, publishable: false, publish_reason: 'no_reading' },
      ]),
    )!
    // neutral is excluded by default (#2042): GA was read but has no clear side, so it has no fill (grey by meetings)
    expect(out.map((s) => [s.state_code, s.readingFill])).toEqual([['AL', 'for'], ['GA', null]])
    expect(out[1]!.speakers_for).toBe(0)
    expect(out[1]!.readingNoSide).toBe(true)
    expect(out[1]!.readingNote).toMatch(/2 meetings read/)
    const inc = topicStanceForMap(
      map([
        { state_code: 'AL', lean_meetings: 6, public_for_meetings: 5, public_against_meetings: 1, publishable: true },
        { state_code: 'GA', lean_meetings: 2, public_for_meetings: 1, public_against_meetings: 1, publishable: false, publish_reason: 'below_floor' },
      ]),
      'public',
      { compare: 'all', neutral: 'include' },
    )!
    expect(inc.map((s) => [s.state_code, s.readingFill])).toEqual([['AL', 'for'], ['GA', 'neutral']])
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
    expect(compareScopeLabel({ compare: 'divergence', neutral: 'include' })).toMatch(/neutral counted/)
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
    expect(k[k.length - 1]).toMatchObject({ key: 'divergence', color: DIVERGENCE_COLORS.stroke, label: 'Highlighted: Significant divergence (Public vs. Officials, excluding neutral)' })
    expect(String(topicReadingKey({ divergence: 'include' }).slice(-1)[0]!.label)).toMatch(/neutral counted/)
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

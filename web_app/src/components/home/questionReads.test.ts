import { describe, expect, it } from 'vitest'
import type { ReadCounts, TopicQuestionReadings } from '../../api/questionReadings'
import {
  drilledStateStance,
  withDrilledState,
  readsAreaLine,
  readsAreaReading,
  readsBasis,
  readsCountyReadings,
  readsDrawnKey,
  readsFill,
  readsHeadline,
  readsNationalPlace,
  readsPassages,
  readsStance,
  readsMeasure,
  sideWordsOf,
  nationalSidesKpi,
  sidesKpi,
  sidedQuestions,
  withoutJevReadings,
} from './questionReads'
import type { TopicCaptionFacts } from '../../api/topics'
import { pickCaption } from '../../utils/storyCaption'
import { DIVIDED_COLOR, countyReadingKey, questionWords, readingColor } from './readingKey'
import { areaSlotColours, countySolid } from './shapeMeasure'

// Test stand-ins shaped like the API, not warehouse figures.
const counts = (o: Partial<ReadCounts>): ReadCounts => ({
  meetings_read: 0,
  meetings_found: 0,
  public_for: 0,
  public_against: 0,
  public_both: 0,
  votes_split: 0,
  votes_unanimous: 0,
  public_speakers_for: 0,
  public_speakers_against: 0,
  official_speakers_for: 0,
  official_speakers_against: 0,
  includes_openpublica: false,
  divergent_meetings: 0,
  same_side_meetings: 0,
  both_sided_meetings: 0,
  ...o,
})

const resp = (o: Partial<TopicQuestionReadings>): TopicQuestionReadings => ({
  topic_id: 1,
  topic_slug: 'data-centers',
  state_code: null,
  state: null,
  area_level: 'county',
  available: true,
  question: 'data-centers.p2-siting',
  question_label: null,
  default_reason: 'explicit',
  sides_comparable: true,
  questions: [],
  totals: counts({}),
  unplaced: counts({}),
  areas: [],
  window: 'all',
  loaded_at: null,
  ...o,
})

describe('the colour rule on the reads (#3077)', () => {
  it('colours only where the public took a side, lighter below 5 meetings, never a split', () => {
    expect(readsFill(counts({ meetings_read: 4 }), true)).toBeNull()
    expect(readsFill(counts({ meetings_read: 4, public_against: 2 }), true)).toBe('against')
    expect(readsFill(counts({ meetings_read: 4, public_for: 4 }), true)).toBe('for')
  })

  it('draws an area where the public took both sides Divided, whole, in the plum constant (#3346)', () => {
    // 'neutral' is the plum of DIVIDED_COLOR on every map: a meeting with both sides, or one for and one against.
    expect(readsFill(counts({ meetings_read: 4, public_for: 1, public_against: 1 }), true)).toBe('neutral')
    expect(readsFill(counts({ meetings_read: 9, public_for: 7, public_against: 3 }), true)).toBe('neutral') // exactly 30% (was 4 and 1 at 20%, changed by #3747)
    expect(readsFill(counts({ meetings_read: 9, public_for: 2, public_both: 1 }), true)).toBe('neutral')
    // one side only keeps its own colour; no sides keeps the meetings shading; All questions draws no side at all
    expect(readsFill(counts({ meetings_read: 9, public_for: 4 }), true)).toBe('for')
    expect(readsFill(counts({ meetings_read: 9 }), true)).toBeNull()
    expect(readsFill(counts({ meetings_read: 9, public_for: 1, public_against: 1 }), false)).toBeNull()
    const m = readsMeasure({ read: 10, for: 7, against: 3, split: 0, silent: 0, publishable: true }) // 30% (was 4 and 1 at 20%, #3747)
    expect(m).toMatchObject({ fill: 'neutral', divided: true, squares: null, thin: false, sided: 10 })
    expect(areaSlotColours(m, false).every((c) => c === DIVIDED_COLOR)).toBe(true)
    expect(countySolid(areaSlotColours(m, false), false)).toBe(DIVIDED_COLOR)
    expect(readsMeasure({ read: 9, for: 4, against: 0, split: 0, silent: 5, publishable: true }).divided).toBeUndefined()
  })

  it('names Divided in the key only where it is drawn, in the colour drawn', () => {
    const items = [
      { key: 'for', label: 'Wants it here', color: readingColor('for', false) },
      { key: 'against', label: 'Not here', color: readingColor('against', false) },
      { key: 'unknown', label: 'Unknown', color: '#999' },
    ]
    const out = readsDrawnKey(items, new Set([readingColor('for', false), DIVIDED_COLOR]), false)
    expect(out.map((i) => i.key)).toEqual(['for', 'divided', 'unknown'])
    expect(out[1]).toMatchObject({ label: 'Divided', color: DIVIDED_COLOR })
    expect(readsDrawnKey(items, new Set([readingColor('for', false)]), false).map((i) => i.key)).not.toContain('divided')
  })

  it('uses the question\'s own side words in the key, else For and Against (#3346)', () => {
    const w = { for: 'Wants it here', against: 'Not here' }
    expect(questionWords('q', false, null, w)).toEqual({ for: 'Wants it here', against: 'Not here' })
    expect(countyReadingKey({ question: 'q', sideWords: w }).filter((i) => i.key === 'for' || i.key === 'against').map((i) => i.label).sort()).toEqual(['Not here', 'Wants it here'])
    // colours stay as set: a restrict question still draws for in red
    expect(countyReadingKey({ question: 'q', sideWords: w, restrict: true }).find((i) => i.key === 'for')!.color).toBe(readingColor('for', false, true))
    expect(questionWords('q', false, null, null)).toEqual({ for: 'For', against: 'Against' })
    const q = (for_label: string | null, against_label: string | null) => resp({ question: 'a.b', questions: [{ slug: 'a.b', label: 'x', for_label, against_label }] })
    expect(sideWordsOf(q('Wants it here', 'Not here'), 'a.b')).toEqual(w)
    expect(sideWordsOf(q(null, 'Not here'), 'a.b')).toBeNull()
    expect(sideWordsOf(q('Wants it here', 'Not here'), 'all')).toBeNull()
    expect(sideWordsOf(resp({ sides_comparable: false, questions: q('a', 'b').questions }), 'a.b')).toBeNull()
  })

  it('puts the question\'s words on the sides row, else spoke for / against', () => {
    const c = counts({ meetings_read: 9, public_for: 6, public_against: 2, public_speakers_for: 6, public_speakers_against: 2 })
    expect(sidesKpi({ place: 'Alabama', counts: c, comparable: true, restrict: false, sideWords: { for: 'Wants it here', against: 'Not here' } })).toMatchObject({ forLabel: 'Wants it here', againstLabel: 'Not here' })
    const plain = sidesKpi({ place: 'Alabama', counts: c, comparable: true, restrict: false })!
    expect(plain.forLabel).toBeUndefined()
    expect(plain.againstLabel).toBeUndefined()
  })

  it('never colours All questions: its questions point different ways', () => {
    expect(readsFill(counts({ meetings_read: 9, public_against: 6 }), false)).toBeNull()
    expect(readsCountyReadings(resp({ question: 'all', sides_comparable: false, areas: [{ ...counts({ meetings_read: 3, public_against: 3 }), area_id: '01073', governments: [], quotes: [] }] })).size).toBe(0)
  })

  it('gives each read county its reading and leaves unread ones out', () => {
    const m = readsCountyReadings(
      resp({
        areas: [
          { ...counts({ meetings_read: 10, public_for: 1, public_against: 1, public_both: 1 }), area_id: '01073', governments: [], quotes: [] },
          { ...counts({ meetings_read: 0 }), area_id: '01001', governments: [], quotes: [] },
        ],
      }),
    )
    expect([...m.keys()]).toEqual(['01073'])
    expect(m.get('01073')).toMatchObject({ read: 10, for: 1, against: 1, split: 1, silent: 7, publishable: true })
  })

  it('shades every state by meetings when no state is coloured, and colours a sided state', () => {
    expect(readsStance(undefined, 'data centers')).toBeUndefined()
    const none = resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 38 }), area_id: 'AL', governments: [], quotes: [] }] })
    expect(readsStance(none, 'data centers')).toBeUndefined()
    // #3346: a state where the public took both sides is drawn Divided (plum), whole
    const split = resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 38, public_for: 1, public_against: 2, public_both: 2 }), area_id: 'AL', governments: [], quotes: [] }] })
    expect(readsStance(split, 'data centers')![0]).toMatchObject({ state_code: 'AL', readingFill: 'neutral', readingThin: false, readingSquares: null })
    const sided = resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 39, public_for: 2 }), area_id: 'AL', governments: [], quotes: [] }] })
    const st = readsStance(sided, 'traffic safety')!
    expect(st).toHaveLength(1)
    expect(st[0]).toMatchObject({ state_code: 'AL', readingFill: 'for', readingThin: true })
  })
})

describe('the plain words', () => {
  it('says the plain count and does not claim a lean below the floor', () => {
    const h = readsHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 38, public_for: 1, public_against: 2, public_both: 2 }), comparable: true })
    expect(h).toBe('In the 38 meetings we read in Alabama, residents who spoke were divided on this question: 2 meetings against it, 2 both, 1 for it.')
    const thin = readsHeadline({ place: 'Alabama', subject: 'traffic safety', counts: counts({ meetings_read: 39, public_for: 2 }), comparable: true })
    expect(thin).toBe('In the 39 meetings we read in Alabama, the public spoke for it in 2. Too few to say which way most residents who spoke went.')
  })

  it('says hardly anyone disagreed when the smaller side is under 20% of the sided meetings (#3346)', () => {
    const q = 'Allow a data center at the proposed location'
    expect(readsHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 20, public_for: 15 }), comparable: true, questionLabel: q })).toBe(
      'Hardly anyone disagreed about whether to allow a data center at the proposed location in the 20 meetings we read in Alabama.',
    )
    // 1 of 6 is 17%
    expect(readsHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 20, public_against: 5, public_for: 1 }), comparable: true })).toBe(
      'Hardly anyone disagreed about this question in the 20 meetings we read in Alabama.',
    )
    // never "Most ... were for it: 15 of 15"
    expect(readsHeadline({ place: 'Alabama', subject: 'x', counts: counts({ meetings_read: 20, public_for: 15 }), comparable: true })).not.toMatch(/Most/)
  })

  it('headlines real disagreement in the question\'s own words, both-side meetings counted (#3346)', () => {
    const c = counts({ meetings_read: 30, public_against: 5, public_for: 1, public_both: 3 })
    expect(readsHeadline({ place: 'Alabama', subject: 'data centers', counts: c, comparable: true, questionLabel: 'Allow it at this site', sideWords: { for: 'Wants it here', against: 'Not here' } })).toBe(
      'In the 30 meetings we read in Alabama, residents who spoke were divided on whether to allow it at this site: 5 meetings not here, 3 both, 1 want it here.',
    )
    // exactly 30% (3 of 10) is divided (was 20% before #3747)
    expect(readsHeadline({ place: 'Alabama', subject: 'x', counts: counts({ meetings_read: 30, public_against: 7, public_for: 3 }), comparable: true })).toBe('In the 30 meetings we read in Alabama, residents who spoke were divided on this question: 7 meetings against it, 3 for it.')
    // no sides at all keeps the empty state
    expect(readsHeadline({ place: 'Alabama', subject: 'x', counts: counts({ meetings_read: 30 }), comparable: true })).toBe('In the 30 meetings we read in Alabama, the public took no side on this question.')
  })

  it('puts the counts and the 20% line behind the info text', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 20, public_for: 15 }), comparable: true, sideWords: { for: 'Wants it here', against: 'Not here' } })
    expect(b).toContain('15 meetings want it here')
    expect(b).toContain('under 20%')
  })

  it('says when nothing is read, and when the public took no side', () => {
    expect(readsHeadline({ place: 'Georgia', subject: 'jobs and workforce', counts: counts({}), comparable: false })).toBe("We haven't read any meetings on jobs and workforce in Georgia yet.")
    expect(readsHeadline({ place: 'Alabama', subject: 'jobs and workforce', counts: counts({ meetings_read: 39 }), comparable: false })).toBe(
      'In the 39 meetings we read in Alabama, the public took no side on any question on jobs and workforce.',
    )
  })

  it('describes a county from its own reads', () => {
    expect(readsAreaLine(counts({ meetings_read: 10, public_for: 1, public_against: 1, public_both: 1 }), true, 'data centers')).toBe(
      'In the meetings we read here, the public spoke for it in 1, against it in 1 and both ways in 1.',
    )
    expect(readsAreaLine(counts({}), true, 'data centers')).toBe("We haven't read any meetings here yet.")
  })

  // #3194 (owner, 2026-12-11): the ⓘ is four plain sentences, in everyday words, from the real count.
  it('the ⓘ says in four plain sentences what we listened to, what a colour means, the rest, and the quote check', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: { meetings_read: 38 }, mapMeetings: 107, comparable: true, questionLabel: 'allow a data center at the proposed location' })
    expect(b).toContain("We've listened to 38 meetings about data centers in Alabama so far.")
    expect(b).toContain('which way the public leaned at its meetings on: allow a data center at the proposed location')
    expect(b).toContain('fewer than 5 meetings')
    // #3202: shaded by the share of recorded meetings, never the count.
    expect(b).toContain('shaded by the share of all the meetings we recorded there')
    expect(b).not.toMatch(/how many meetings|darker means more/)
    expect(b).toContain('checked word for word')
    expect(b.split(/(?<=[.!?])\s+/).length).toBeLessThanOrEqual(4)
  })

  it('leaves out the jargon and the second count that confused readers', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: { meetings_read: 33 }, mapMeetings: 107, comparable: false })
    expect(b).not.toMatch(/\b107\b/)
    expect(b).not.toMatch(/Read so far|The map counts|Not every meeting read|one load|transcribed by Gemini|not in the sides/)
    expect(b).toContain('Pick a question to see where the public was for or against it.')
  })

  it('#3202: the ⓘ names the share, the years, the floor and the place\'s own counts, still in four sentences', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'jobs and workforce', counts: { meetings_read: 4 }, comparable: false, share: { topic: 479, recorded: 10388 } })
    expect(b).toContain('every year we have')
    expect(b).toContain('(in Alabama, 479 of 10,388, or 4.6%)')
    expect(b).toContain('fewer than 20 recorded meetings or 3 on jobs and workforce')
    expect(b.split(/(?<=[.!?])\s+/).length).toBeLessThanOrEqual(4)
  })

  it('says plainly when nothing has been listened to yet', () => {
    const z = readsBasis({ place: 'Madison County', subject: 'data centers', counts: { meetings_read: 0 }, mapMeetings: 12, comparable: false })
    expect(z).toContain("We haven't listened to any meetings about data centers in Madison County yet.")
  })

  it('names the states read on the national map, never the whole country', () => {
    expect(readsNationalPlace(resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 3 }), area_id: 'AL', name: 'Alabama', governments: [], quotes: [] }] }))).toBe('Alabama')
    expect(readsNationalPlace(resp({ areas: [] }))).toBe('the United States')
    // #4566: past three states, a count the headline can sit in ("in the 12 meetings we read in 4 states").
    const st = (id: string) => ({ ...counts({ meetings_read: 3 }), area_id: id, name: id, governments: [], quotes: [] })
    const four = resp({ area_level: 'state', areas: [st('AL'), st('GA'), st('TX'), st('OH')] })
    expect(readsNationalPlace(four)).toBe('4 states')
    expect(readsHeadline({ place: readsNationalPlace(four), subject: 'x', counts: counts({ meetings_read: 12 }), comparable: true })).toBe(
      'In the 12 meetings we read in 4 states, the public took no side on this question.',
    )
  })
})

describe('the key and the quotes', () => {
  it('keeps only the side colours drawn, one lighter row per side drawn', () => {
    const items = [
      { key: 'for', label: 'For', color: readingColor('for') },
      { key: 'against', label: 'Against', color: readingColor('against') },
      { key: 'lighter', label: 'Lighter', color: readingColor('against', true) },
      { key: 'unknown', label: 'Unknown', color: '#999' },
    ]
    const out = readsDrawnKey(items, new Set([readingColor('for', true)]), false)
    expect(out.map((i) => i.key)).toEqual(['lighter-for', 'unknown'])
    expect(out[0]!.color).toBe(readingColor('for', true))
  })

  it("opens our meeting page at the quote's second", () => {
    const p = readsPassages({ quotes: [{ video_id: 'AqiDrz7i1Mg', start_seconds: 4758, proposition_slug: 'data-centers.p2-siting', side: 'against', speaker_group: 'public', quote: 'q' }] })
    expect(p[0]).toMatchObject({ meeting_href: '/meetings/video/AqiDrz7i1Mg?t=4758', youtube_id: 'AqiDrz7i1Mg', side: 'against' })
  })

  it('opens an Open Publica read on its own meeting page (#3217)', () => {
    const p = readsPassages({ quotes: [{ video_id: 'openpublica:6a5d54cd', start_seconds: 90, proposition_slug: 'data-centers.p2-siting', side: 'for', speaker_group: 'public', quote: 'q' }] })
    expect(p[0]).toMatchObject({ meeting_href: '/meetings/openpublica/6a5d54cd?t=90', youtube_id: null })
  })

  it('has no meeting page when the quote has no video_id (#3161)', () => {
    const p = readsPassages({ quotes: [{ video_id: '  ', start_seconds: 12, proposition_slug: 'data-centers.p2-siting', side: 'for', speaker_group: 'public', quote: 'q' }] })
    expect(p[0]!.meeting_href).toBeNull()
  })
})

describe('the caption reads no Jev (#3044)', () => {
  it('drops every transcript reading and keeps our own counts', () => {
    const facts = {
      topic: 'data-centers', topic_id: 1, scope: { level: 'state', state_code: 'AL', state: 'Alabama', city: null },
      meetings: 107, states: [], top_state: 'AL', ratio_to_next: null, place: null, places: null,
      speakers: null, lean_meetings: 40, public_against_meetings: 5, public_for_meetings: 0, public_split_meetings: 0,
      public_silent_meetings: 30, disagreement_meetings: 2, disagreement_states: 1, official_for_meetings: 3,
      wider: [{ level: 'national', state_code: null, state: null, lean_meetings: 9, public_against_meetings: 9, public_against_states: 1, disagreement_meetings: 0 }],
    } as unknown as TopicCaptionFacts
    const clean = withoutJevReadings(facts)!
    expect(clean.meetings).toBe(107)
    expect([clean.lean_meetings, clean.public_against_meetings, clean.public_silent_meetings, clean.disagreement_meetings, clean.official_for_meetings, clean.wider]).toEqual([null, null, null, null, null, null])
    const scope = { level: 'state', stateCode: 'AL', state: 'Alabama', city: null } as unknown as Parameters<typeof pickCaption>[2]
    expect(['position', 'sentiment', 'disagreement']).not.toContain(pickCaption('data-centers', clean, scope).kind)
    expect(withoutJevReadings(null)).toBeNull()
  })
})

describe('the left column sides row (#3179)', () => {
  const area = (id: string, name: string, o: Partial<ReadCounts>) => ({ ...counts(o), area_id: id, name, governments: [], quotes: [] })
  const national = resp({
    area_level: 'state',
    totals: counts({ meetings_read: 9, public_for: 1, public_against: 2, public_both: 2 }),
    areas: [area('XA', 'Testland', { meetings_read: 9, public_for: 1, public_against: 2, public_both: 2 })] as TopicQuestionReadings['areas'],
  })

  it('national, nothing hovered: the totals, for the states read, the same counts the headline prints', () => {
    const k = nationalSidesKpi(national, null, null, false)!
    expect(k).toMatchObject({ place: 'Testland', read: true, for: 1, against: 2, both: 2 })
    const head = readsHeadline({ place: 'Testland', subject: 'data centers', counts: national.totals, comparable: true })
    expect(head).toBe('In the 9 meetings we read in Testland, residents who spoke were divided on this question: 2 meetings against it, 2 both, 1 for it.')
    expect(k.words).toBe('In the meetings we read in Testland, the public spoke for it in 1, against it in 2 and both ways in 2.')
  })

  it('a hovered state shows its own row; a state nobody read shows "—" (null), never 0', () => {
    expect(nationalSidesKpi(national, 'XA', 'Testland', false)).toMatchObject({ place: 'Testland', for: 1, against: 2, both: 2 })
    const none = nationalSidesKpi(national, 'XB', 'Otherland', false)!
    expect(none).toMatchObject({ place: 'Otherland', read: false, for: null, against: null, both: null })
    expect(none.words).toBe("We haven't read any meetings in Otherland yet.")
  })

  it('a drilled state reads its totals and a hovered county its own row', () => {
    const state = resp({ state_code: 'XA', totals: counts({ meetings_read: 9, public_for: 1, public_against: 2, public_both: 2 }) })
    expect(sidesKpi({ place: 'Testland', counts: state.totals, comparable: true, restrict: false })).toMatchObject({ for: 1, against: 2, both: 2 })
    expect(sidesKpi({ place: 'Test County', counts: counts({ meetings_read: 3, public_against: 1 }), comparable: true, restrict: false })).toMatchObject({ place: 'Test County', for: 0, against: 1, both: 0 })
    expect(sidesKpi({ place: 'Test County', counts: { meetings_read: 0 }, comparable: true, restrict: false })).toMatchObject({ read: false, for: null })
  })

  it('draws nothing under All questions, with no reads, or for a county-level answer on the national map', () => {
    expect(sidesKpi({ place: 'Testland', counts: national.totals, comparable: false, restrict: false })).toBeNull()
    expect(nationalSidesKpi({ ...national, sides_comparable: false }, null, null, false)).toBeNull()
    expect(nationalSidesKpi({ ...national, available: false }, null, null, false)).toBeNull()
    expect(nationalSidesKpi(undefined, null, null, false)).toBeNull()
    expect(nationalSidesKpi({ ...national, area_level: 'county' }, null, null, false)).toBeNull()
  })

  it('never says hardly anyone disagreed where a counted comment can sum up many speakers (#4029)', () => {
    const c = (includes_openpublica: boolean) =>
      counts({ meetings_read: 39, public_for: 1, public_against: 8, public_both: 1, public_speakers_for: 2, public_speakers_against: 9, includes_openpublica })
    const head = (op: boolean) => readsHeadline({ place: 'Testland', subject: 'health care', counts: c(op), comparable: true, questionLabel: 'fluoridate community drinking water' })
    expect(head(false)).toMatch(/^Hardly anyone disagreed/)
    expect(head(true)).toBe(
      "On whether to fluoridate community drinking water, we counted 9 against and 2 for in the 39 meetings we read in Testland. Some of these sum up many speakers, so they don't show how many people were on each side.",
    )
    const basis = readsBasis({ place: 'Testland', subject: 'health care', counts: c(true), comparable: true, questionLabel: 'fluoridate community drinking water' })
    expect(basis).toContain('We counted 2 for and 9 against.')
    expect(basis).not.toContain('hardly anyone disagreed')
  })

  it('credits Open Publica behind the ⓘ only where its summaries are part of the counts (#3933)', () => {
    const basis = (includes_openpublica: boolean) =>
      sidesKpi({ place: 'Testland', counts: counts({ meetings_read: 3, public_for: 1, includes_openpublica }), comparable: true, restrict: false })!.basis
    expect(basis(true)).toContain('openpublica.com')
    expect(basis(true)).toContain('may have some wrong')
    expect(basis(false)).not.toContain('Open Publica')
    const map = (includes_openpublica: boolean) =>
      readsBasis({ place: 'Testland', subject: 'entertainment', counts: counts({ meetings_read: 3, public_for: 1, includes_openpublica }), comparable: true })
    expect(map(true)).toContain('openpublica.com')
    expect(map(true)).not.toContain('listened to')
    expect(map(false)).toContain("We've listened to 3 meetings")
    expect(map(false)).not.toContain('Open Publica')
  })

  it('takes the map\'s colours: for is teal, and red on a restrict question', () => {
    const plain = sidesKpi({ place: 'Testland', counts: national.totals, comparable: true, restrict: false })!
    expect(plain.forColor).toBe(readingColor('for', false, false))
    expect(plain.againstColor).toBe(readingColor('against', false, false))
    const rs = sidesKpi({ place: 'Testland', counts: national.totals, comparable: true, restrict: true })!
    expect(rs.forColor).toBe(readingColor('for', false, true))
    expect(rs.forColor).toBe(plain.againstColor)
  })
})

describe('the Question menu lists only questions residents took a side on (#3400)', () => {
  const qs = [{ slug: 'a' }, { slug: 'b' }, { slug: 'c' }]
  it('drops the questions with no resident side in scope', () => {
    expect(sidedQuestions(qs, { a: 3, b: 0, c: 1 }).map((q) => q.slug)).toEqual(['a', 'c'])
  })
  it('hides the menu when none has a side', () => {
    expect(sidedQuestions(qs, { a: 0, b: 0, c: 0 })).toEqual([])
    expect(sidedQuestions(qs, { a: 0, b: 0, c: 0 }, 'b')).toEqual([])
  })
  it('keeps an asked question whose link must stay valid', () => {
    expect(sidedQuestions(qs, { a: 3, b: 0, c: 0 }, 'b').map((q) => q.slug)).toEqual(['a', 'b'])
  })
  it('falls back to every question from an API without the field', () => {
    expect(sidedQuestions(qs, undefined)).toHaveLength(3)
  })
  it('flags a read place where no side was taken', () => {
    expect(sidesKpi({ place: 'T', counts: { meetings_read: 4 }, comparable: true, restrict: false })?.noSide).toBe(true)
    expect(sidesKpi({ place: 'T', counts: { meetings_read: 4, public_for: 1 }, comparable: true, restrict: false })?.noSide).toBeUndefined()
    expect(sidesKpi({ place: 'T', counts: { meetings_read: 0 }, comparable: true, restrict: false })?.noSide).toBeUndefined()
  })
})

describe('Divided is on residents, not meetings (#3747)', () => {
  // Texas on the data-centers question: meetings for 0, against 2, both 1; residents 1 for, 14 against.
  const texas = counts({ meetings_read: 3, public_for: 0, public_against: 2, public_both: 1, public_speakers_for: 1, public_speakers_against: 14 })
  it('Texas is not Divided and is drawn light against, on every path', () => {
    expect(readsFill(texas, true)).toBe('against')
    const m = readsMeasure(readsAreaReading(texas))
    expect(m).toMatchObject({ fill: 'against', thin: true })
    expect(m.divided).toBeUndefined()
    const area = { ...texas, area_id: 'TX', name: 'Texas', governments: [], quotes: [] }
    const st = readsStance(resp({ area_level: 'state', areas: [area] }), 'data centers')!
    expect(st[0]).toMatchObject({ readingFill: 'against', readingThin: true })
  })
  it('North Dakota (0/0/1, 1 and 14) takes the residents\' side, not grey', () => {
    const nd = counts({ meetings_read: 2, public_both: 1, public_speakers_for: 1, public_speakers_against: 14 })
    expect(readsFill(nd, true)).toBe('against')
  })
  it('the headline and the ⓘ use the same line: hardly anyone disagreed, in residents', () => {
    const c = counts({ meetings_read: 9, public_for: 1, public_against: 3, public_both: 2, public_speakers_for: 1, public_speakers_against: 14 })
    expect(readsHeadline({ place: 'Texas', subject: 'data centers', counts: c, comparable: true })).toBe('Hardly anyone disagreed about this question in the 9 meetings we read in Texas: 14 against and 1 for.')
    const basis = readsBasis({ place: 'Texas', subject: 'data centers', counts: c, comparable: true })
    expect(basis).toContain('15 residents took a side: 1 for and 14 against')
    expect(basis).toContain('under 20% of the residents who took a side')
    expect(basis).toContain('divided when it is 30% or more')
  })
  it('headline: 2 and 7 (22%) is not Divided and not "hardly anyone"; 1 and 14 is hardly anyone; 3 and 7 is divided (30%)', () => {
    const h = (f: number, a: number) => readsHeadline({ place: 'Texas', subject: 'x', counts: counts({ meetings_read: 9, public_both: 6, public_speakers_for: f, public_speakers_against: a }), comparable: true })
    expect(h(2, 7)).toBe('On this question, most residents spoke against it in the 9 meetings we read in Texas: 7 against and 2 for.')
    expect(h(2, 7)).not.toMatch(/hardly anyone/i)
    expect(h(1, 14)).toMatch(/^Hardly anyone disagreed/)
    expect(h(3, 7)).toMatch(/^In the 9 meetings we read in Texas, residents who spoke were divided/)
    expect(readsFill(counts({ meetings_read: 9, public_both: 6, public_speakers_for: 2, public_speakers_against: 7 }), true)).toBe('against')
    expect(readsFill(counts({ meetings_read: 9, public_both: 6, public_speakers_for: 3, public_speakers_against: 7 }), true)).toBe('neutral')
  })
  it('still Divided where residents split 30% or more; meetings are the fallback without people counts', () => {
    expect(readsFill(counts({ meetings_read: 9, public_for: 1, public_against: 3, public_speakers_for: 4, public_speakers_against: 9 }), true)).toBe('neutral')
    expect(readsFill(counts({ meetings_read: 3, public_against: 2, public_both: 1 }), true)).toBe('neutral')
  })
})

describe('Divided needs 5 residents, headline and map (#3747)', () => {
  const c = (f: number, a: number) => counts({ meetings_read: 9, public_for: 3, public_against: 3, public_speakers_for: f, public_speakers_against: a })
  it('1 and 1: no side colour, "too few" headline; 2 and 3: Divided; 1 and 3: light larger side', () => {
    expect(readsFill(c(1, 1), true)).toBeNull()
    expect(readsHeadline({ place: 'Kentucky', subject: 'x', counts: c(1, 1), comparable: true })).toMatch(/^In the 9 meetings we read in Kentucky, .*Too few to say which way most residents who spoke went\.$/)
    expect(readsFill(c(2, 3), true)).toBe('neutral')
    expect(readsHeadline({ place: 'Louisiana', subject: 'x', counts: c(2, 3), comparable: true })).toMatch(/^In the 9 meetings we read in Louisiana, residents who spoke were divided/)
    const utah = counts({ meetings_read: 3, public_against: 3, public_speakers_for: 1, public_speakers_against: 3 })
    expect(readsFill(utah, true)).toBe('against')
    expect(readsMeasure(readsAreaReading(utah))).toMatchObject({ fill: 'against', thin: true })
  })
})

describe('the drilled state colours from its own read (#3408)', () => {
  const al = resp({ state_code: 'AL', state: 'Alabama', area_level: 'county', totals: counts({ meetings_read: 8, meetings_found: 20, public_against: 6 }) })
  it("builds the drilled state's row from the state's totals alone", () => {
    const row = drilledStateStance(al, 'AL')
    expect(row?.state_code).toBe('AL')
    expect(row?.readingFill).toBe('against')
    expect(row?.speakers_against).toBe(6)
    expect(row?.meetings).toBe(20)
  })
  it("is null for another state's read, a national read, an incomparable question or nothing read", () => {
    expect(drilledStateStance(al, 'GA')).toBeNull()
    expect(drilledStateStance(resp({ state_code: null, area_level: 'state' }), 'AL')).toBeNull()
    expect(drilledStateStance({ ...al, sides_comparable: false }, 'AL')).toBeNull()
    expect(drilledStateStance({ ...al, totals: counts({}) }, 'AL')).toBeNull()
    expect(drilledStateStance(undefined, 'AL')).toBeNull()
    // Read, but nobody took a side: no row, so the map shades the state by its meetings as before.
    expect(drilledStateStance({ ...al, totals: counts({ meetings_read: 8 }) }, 'AL')).toBeNull()
  })
  it('never takes the national colour for the drilled state, and needs no national read to colour it', () => {
    const own = drilledStateStance(al, 'AL')
    // Before the national read is in: the drilled state's own row alone.
    expect(withDrilledState(undefined, own, 'AL')).toEqual([own])
    // After: the national row for AL (a stale "for") is replaced; its hover words are kept; other states stay.
    const national = [
      { ...own!, readingFill: 'for' as const, speakers_for: 9, speakers_against: 0, readingNote: 'Alabama: national words' },
      { ...own!, state_code: 'GA', readingFill: 'for' as const },
    ]
    const out = withDrilledState(national, own, 'AL')!
    const drilled = out.find((s) => s.state_code === 'AL')!
    expect(drilled.readingFill).toBe('against')
    expect(drilled.speakers_for).toBe(0)
    expect(drilled.readingNote).toBe('Alabama: national words')
    expect(out.find((s) => s.state_code === 'GA')?.readingFill).toBe('for')
  })
  it('leaves the national rows alone nationally or with no own row', () => {
    const national = [{ ...drilledStateStance(al, 'AL')!, readingFill: 'for' as const }]
    expect(withDrilledState(national, null, 'AL')).toBe(national)
    expect(withDrilledState(national, drilledStateStance(al, 'AL'), null)).toBe(national)
  })
})

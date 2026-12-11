import { describe, expect, it } from 'vitest'
import type { ReadCounts, TopicQuestionReadings } from '../../api/questionReadings'
import {
  readsAreaLine,
  readsBasis,
  readsCountyReadings,
  readsDrawnKey,
  readsFill,
  readsHeadline,
  readsNationalPlace,
  readsPassages,
  readsStance,
  nationalSidesKpi,
  sidesKpi,
  withoutJevReadings,
} from './questionReads'
import type { TopicCaptionFacts } from '../../api/topics'
import { pickCaption } from '../../utils/storyCaption'
import { readingColor } from './readingKey'

// Test stand-ins shaped like the API, not warehouse figures.
const counts = (o: Partial<ReadCounts>): ReadCounts => ({
  meetings_read: 0,
  meetings_found: 0,
  public_for: 0,
  public_against: 0,
  public_both: 0,
  public_speakers_for: 0,
  public_speakers_against: 0,
  official_speakers_for: 0,
  official_speakers_against: 0,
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
  loaded_at: null,
  ...o,
})

describe('the colour rule on the reads (#3077)', () => {
  it('colours only where the public took a side, lighter below 5 meetings, never a split', () => {
    expect(readsFill(counts({ meetings_read: 4 }), true)).toBeNull()
    expect(readsFill(counts({ meetings_read: 4, public_against: 2 }), true)).toBe('against')
    expect(readsFill(counts({ meetings_read: 4, public_for: 1, public_against: 1 }), true)).toBeNull()
    expect(readsFill(counts({ meetings_read: 9, public_for: 4, public_against: 1 }), true)).toBe('for')
    expect(readsFill(counts({ meetings_read: 9, public_for: 2, public_against: 2, public_both: 1 }), true)).toBeNull()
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
    const split = resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 38, public_for: 1, public_against: 2, public_both: 2 }), area_id: 'AL', governments: [], quotes: [] }] })
    expect(readsStance(split, 'data centers')).toBeUndefined()
    const sided = resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 39, public_for: 2 }), area_id: 'AL', governments: [], quotes: [] }] })
    const st = readsStance(sided, 'traffic safety')!
    expect(st).toHaveLength(1)
    expect(st[0]).toMatchObject({ state_code: 'AL', readingFill: 'for', readingThin: true })
  })
})

describe('the plain words', () => {
  it('says the plain count and does not claim a lean below the floor', () => {
    const h = readsHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 38, public_for: 1, public_against: 2, public_both: 2 }), comparable: true })
    expect(h).toBe('Alabama is split: in the meetings we read, the public spoke for it in 1, against it in 2 and both ways in 2.')
    const thin = readsHeadline({ place: 'Alabama', subject: 'traffic safety', counts: counts({ meetings_read: 39, public_for: 2 }), comparable: true })
    expect(thin).toBe('In the meetings we read in Alabama, the public spoke for it in 2. Too few to say which way Alabama leans.')
  })

  it('claims a lean only with 5 or more sided meetings and a majority', () => {
    const h = readsHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 20, public_against: 5, public_for: 1 }), comparable: true })
    expect(h).toBe('Most Alabama meetings where the public took a side were against it: 5 of 6.')
  })

  it('says when nothing is read, and when the public took no side', () => {
    expect(readsHeadline({ place: 'Georgia', subject: 'jobs and workforce', counts: counts({}), comparable: false })).toBe("We haven't read any meetings on jobs and workforce in Georgia yet.")
    expect(readsHeadline({ place: 'Alabama', subject: 'jobs and workforce', counts: counts({ meetings_read: 39 }), comparable: false })).toBe(
      'In the meetings we read in Alabama, the public took no side on any question on jobs and workforce.',
    )
  })

  it('describes a county from its own reads', () => {
    expect(readsAreaLine(counts({ meetings_read: 10, public_for: 1, public_against: 1, public_both: 1 }), true, 'data centers')).toBe(
      'In the meetings we read here, the public spoke for it in 1, against it in 1 and both ways in 1.',
    )
    expect(readsAreaLine(counts({}), true, 'data centers')).toBe("We haven't read any meetings here yet.")
  })

  it('the ⓘ states the coverage, what a side is and the source', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: { meetings_read: 38 }, mapMeetings: 107, comparable: true, questionLabel: 'allow a data center at the proposed location' })
    expect(b).toContain('Read so far: 38 meetings on data centers in Alabama.')
    expect(b).not.toContain('whatever it was about')
    expect(b).toContain('"for" means for: allow a data center at the proposed location')
    expect(b).toContain('transcribed by Gemini and read by Claude')
    expect(b).toContain('checked word for word')
    expect(b).toContain('Meetings not read yet are not in the sides')
  })

  // #3176: AL data centers on the local site: the card and the map say 107, the reads' meetings_found said 95, and 5 of
  // the 33 meetings read are outside the 107. The ⓘ names the map's 107 only, and never says "read 33 of 107".
  it('names one count of meetings on the topic, the map\'s, and never a second total', () => {
    const counts = { meetings_read: 33, meetings_found: 95 }
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts, mapMeetings: 107, comparable: false })
    expect(b).toContain('Read so far: 33 meetings on data centers in Alabama.')
    expect(b).toContain('The map counts 107 meetings on data centers in Alabama, the ones whose transcripts name it.')
    expect(b).toContain('Not every meeting read is among them')
    expect(b).not.toMatch(/\b95\b/)
    expect(b).not.toMatch(/found on it|out of the|Found:/)
    expect(b).not.toMatch(/33 of (the )?107/)
    // #3202: the shading is the share of recorded meetings, never the count; the measure and floor are behind the ⓘ.
    expect(b).toContain('shaded by the share of their recorded meetings that were on data centers')
    expect(b).not.toContain('shaded by its count')
  })

  it('#3202: names the place\'s own share counts when given', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'jobs and workforce', counts: { meetings_read: 4 }, comparable: false, share: { topic: 479, recorded: 10388 } })
    expect(b).toContain('In Alabama, 479 of 10,388 recorded meetings were on jobs and workforce (4.6%).')
    expect(b).toContain('fewer than 20 recorded meetings, or fewer than 3 on jobs and workforce')
  })

  it('leaves the map\'s count out where there is none for the place (the national ⓘ, or still loading)', () => {
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: { meetings_read: 33 }, comparable: false })
    expect(b).toContain('Read so far: 33 meetings on data centers in Alabama.')
    expect(b).not.toContain('The map counts')
    expect(b).not.toMatch(/\b95\b/)
    // A county whose reads outnumber its transcript count still reads true: no "of", no subset claim.
    const c = readsBasis({ place: 'Jefferson County', subject: 'jobs and workforce', counts: { meetings_read: 4 }, mapMeetings: 2, comparable: false })
    expect(c).toContain('Read so far: 4 meetings on jobs and workforce in Jefferson County.')
    expect(c).toContain('The map counts 2 meetings on jobs and workforce in Jefferson County')
    // Nothing read yet: the map's count stands alone, with no line about meetings read.
    const z = readsBasis({ place: 'Madison County', subject: 'data centers', counts: { meetings_read: 0 }, mapMeetings: 12, comparable: false })
    expect(z).toContain('Read so far: 0 meetings on data centers in Madison County.')
    expect(z).toContain('The map counts 12 meetings on data centers in Madison County, the ones whose transcripts name it.')
    expect(z).not.toContain('Not every meeting read')
  })

  it('names the states read on the national map, never the whole country', () => {
    expect(readsNationalPlace(resp({ area_level: 'state', areas: [{ ...counts({ meetings_read: 3 }), area_id: 'AL', name: 'Alabama', governments: [], quotes: [] }] }))).toBe('Alabama')
    expect(readsNationalPlace(resp({ areas: [] }))).toBe('the United States')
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
    expect(head).toContain('for it in 1')
    expect(head).toContain('against it in 2')
    expect(head).toContain('both ways in 2')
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

  it('takes the map\'s colours: for is teal, and red on a restrict question', () => {
    const plain = sidesKpi({ place: 'Testland', counts: national.totals, comparable: true, restrict: false })!
    expect(plain.forColor).toBe(readingColor('for', false, false))
    expect(plain.againstColor).toBe(readingColor('against', false, false))
    const rs = sidesKpi({ place: 'Testland', counts: national.totals, comparable: true, restrict: true })!
    expect(rs.forColor).toBe(readingColor('for', false, true))
    expect(rs.forColor).toBe(plain.againstColor)
  })
})

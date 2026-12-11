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
    const b = readsBasis({ place: 'Alabama', subject: 'data centers', counts: { meetings_read: 38, meetings_found: 93 }, comparable: true, questionLabel: 'allow a data center at the proposed location' })
    expect(b).toContain('Read so far: 38 meetings at the governments in Alabama where data centers came up')
    expect(b).toContain('whatever it was about')
    expect(b).toContain('our transcripts tie 93 meetings in Alabama to data centers')
    expect(b).toContain('"for" means for: allow a data center at the proposed location')
    expect(b).toContain('transcribed by Gemini and read by Claude')
    expect(b).toContain('checked word for word')
    expect(b).toContain('Meetings not read yet are not in the sides')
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

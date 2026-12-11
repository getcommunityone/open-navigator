import { describe, expect, it } from 'vitest'
import type { ReadArea, ReadCounts, TopicQuestionReadings } from '../../api/questionReadings'
import {
  AGREE_COLORS,
  LAYER_BASE,
  VOTE_COLORS,
  divergenceAreaLine,
  divergenceHeadline,
  divergenceKpi,
  layerOptions,
  layerPaint,
  layerStance,
  parseReadsLayer,
  resolveReadsLayer,
  voteEvidence,
  votesAreaLine,
  votesBasis,
  votesHeadline,
  votesKpi,
  writeReadsLayer,
} from './compareLayers'
import { BOX_COLORS } from './storyColors'

// Test stand-ins shaped like the API, not warehouse figures.
const counts = (o: Partial<ReadCounts> = {}): ReadCounts => ({
  meetings_read: 0,
  meetings_found: 0,
  public_for: 0,
  public_against: 0,
  public_both: 0,
  public_speakers_for: 0,
  public_speakers_against: 0,
  official_speakers_for: 0,
  official_speakers_against: 0,
  divergent_meetings: 0,
  same_side_meetings: 0,
  both_sided_meetings: 0,
  votes_passed: 0,
  votes_failed: 0,
  ...o,
})
const area = (id: string, o: Partial<ReadArea> = {}): ReadArea => ({ area_id: id, name: null, governments: [], quotes: [], votes: [], divergence_quotes: [], ...counts(), ...o })
const resp = (o: Partial<TopicQuestionReadings>): TopicQuestionReadings => ({
  topic_id: 1,
  topic_slug: 'data-centers',
  state_code: 'AL',
  state: 'Alabama',
  area_level: 'county',
  available: true,
  question: 'data-centers.p2-siting',
  question_label: 'allow a data center at the proposed site',
  default_reason: 'most_sides',
  sides_comparable: true,
  questions: [],
  totals: counts(),
  unplaced: counts(),
  areas: [],
  loaded_at: null,
  ...o,
})
const sp = (q: string) => new URLSearchParams(q)

describe('the layer in the URL (#3195)', () => {
  it('reads compare=votes|divergence|survey; officials is votes; anything else is Public comments', () => {
    expect(parseReadsLayer(sp('compare=votes'))).toBe('votes')
    expect(parseReadsLayer(sp('compare=officials'))).toBe('votes')
    expect(parseReadsLayer(sp('compare=divergence'))).toBe('divergence')
    expect(parseReadsLayer(sp('compare=survey'))).toBe('survey')
    expect(parseReadsLayer(sp('compare=all'))).toBe('public')
    expect(parseReadsLayer(sp(''))).toBe('public')
  })
  it('writes the layer, leaving the default out and the question alone', () => {
    expect(writeReadsLayer(sp('proposition=x'), 'votes').toString()).toBe('proposition=x&compare=votes')
    expect(writeReadsLayer(sp('compare=votes&proposition=x'), 'public').toString()).toBe('proposition=x')
  })
})

describe('the Compare menu options: no colour without data', () => {
  const o = { place: 'Alabama', subject: 'data centers', survey: false }
  it('disables Official votes and Officials vs. public with plain words where the scope has none', () => {
    const opts = layerOptions(resp({ totals: counts({ votes_passed: 0, both_sided_meetings: 0 }) }), o)
    expect(opts.map((x) => x.layer)).toEqual(['public', 'votes', 'divergence'])
    expect(opts[1]).toMatchObject({ disabled: true, label: 'Official votes (no vote on data centers read in Alabama yet)' })
    expect(opts[2]).toMatchObject({ disabled: true, label: 'Officials vs. public (no meeting read in Alabama where both took a side)' })
    expect(resolveReadsLayer('votes', opts)).toBe('public')
  })
  it('offers them where the reads have votes or meetings where both took a side', () => {
    const opts = layerOptions(resp({ totals: counts({ votes_passed: 11, both_sided_meetings: 2 }) }), o)
    expect(opts.every((x) => !x.disabled)).toBe(true)
    expect(resolveReadsLayer('votes', opts)).toBe('votes')
    expect(resolveReadsLayer('divergence', opts)).toBe('divergence')
  })
  it('lists Survey only for a topic with a survey measure', () => {
    expect(layerOptions(resp({}), { ...o, survey: true }).map((x) => x.layer)).toContain('survey')
    expect(resolveReadsLayer('survey', layerOptions(resp({}), o))).toBe('public')
  })
  it('disables nothing while the reads load, so the reader choice is kept', () => {
    expect(layerOptions(null, o).every((x) => !x.disabled)).toBe(true)
  })
})

describe('Official votes: coloured by outcome, never by side', () => {
  const d = resp({
    totals: counts({ votes_passed: 3, votes_failed: 1, meetings_read: 9 }),
    areas: [area('01073', { votes_passed: 2 }), area('01001', { votes_failed: 1 }), area('01003', { votes_passed: 1, votes_failed: 1 }), area('01005', { meetings_read: 4 })],
  })
  const paint = layerPaint(d, 'votes', { subject: 'data centers', baseIds: ['01073', '01001', '01003', '01005', '01007'] })!
  it('fills passed, failed and both with the vote colours; others are the plain base', () => {
    expect(paint.fills.get('01073')).toBe(VOTE_COLORS.passed)
    expect(paint.fills.get('01001')).toBe(VOTE_COLORS.failed)
    expect(paint.fills.get('01003')).toBe(VOTE_COLORS.mixed)
    expect(paint.fills.has('01005')).toBe(false)
    expect(Object.values(VOTE_COLORS)).not.toContain(BOX_COLORS.for)
    expect(Object.values(VOTE_COLORS)).not.toContain(BOX_COLORS.against)
  })
  it('keys only the colours drawn, and the base', () => {
    expect(paint.legend.map((l) => l.label)).toEqual(['Votes passed', 'Votes failed', 'Some passed, some failed', 'No vote read'])
    expect(paint.legend[3]!.color).toBe(LAYER_BASE)
    // An area the map can't place adds no key row.
    const unplaced = layerPaint(resp({ areas: [area('01073', { votes_passed: 2 }), area('99999', { votes_failed: 1 })] }), 'votes', { subject: 'data centers', baseIds: ['01073'] })!
    expect(unplaced.legend.map((l) => l.label)).toEqual(['Votes passed'])
    const onlyPassed = layerPaint(resp({ areas: [area('01073', { votes_passed: 2 })] }), 'votes', { subject: 'data centers', baseIds: ['01073'] })!
    expect(onlyPassed.legend.map((l) => l.label)).toEqual(['Votes passed'])
  })
  it('says the plain count, and that passed is not a side', () => {
    expect(votesHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ votes_passed: 11 }) })).toBe('In the meetings we read in Alabama, 11 votes on data centers passed and none failed.')
    expect(votesHeadline({ place: 'Alabama', subject: 'data centers', counts: counts() })).toBe("We haven't read a vote on data centers in Alabama that passed or failed yet.")
    const basis = votesBasis({ place: 'Alabama', subject: 'data centers', counts: counts({ meetings_read: 33 }) })
    expect(basis).toContain('Passed is not a side')
    expect(basis).toContain('never for or against')
    expect(basis).toContain('Read so far: 33 meetings on data centers in Alabama.')
  })
  it('gives a county its own line, counting votes put off apart', () => {
    expect(votesAreaLine(area('x', { votes_passed: 2, votes: [{ video_id: 'v', result: 'passed' }, { video_id: 'v', result: 'passed' }, { video_id: 'w', result: 'continued' }] }), 'data centers')).toBe(
      '2 votes on data centers passed and none failed here. Votes put off or not decided are listed in the card, not coloured.',
    )
    expect(votesAreaLine(undefined, 'data centers')).toBe('No vote on data centers read here.')
  })
  it('the left column row: passed and failed, a swatch only beside a count drawn, "—" where none read', () => {
    const k = votesKpi('Alabama', counts({ votes_passed: 11 }), 'data centers')
    expect(k.cells!.map((c) => [c.label, c.value, c.color])).toEqual([
      ['passed', 11, VOTE_COLORS.passed],
      ['failed', 0, null],
    ])
    const none = votesKpi('Texas', null, 'data centers')
    expect(none.read).toBe(false)
    expect(none.cells!.map((c) => c.value)).toEqual([null, null])
    expect(none.heading).toBe('No vote on data centers read in Texas yet')
  })
  it('the card names the item, outcome and tally, and opens our meeting at the vote', () => {
    const [v, w] = voteEvidence({
      votes: [
        { video_id: 'abc', item_title: 'Data center ordinance', citation: 'ZAC 1', ayes: 7, nays: 0, result: 'passed', start_seconds: 3111, motion_by: 'Mr. Way', jurisdiction_name: 'Decatur' },
        { video_id: 'def', item_title: 'Moratorium', result: 'passed', start_seconds: null },
      ],
    })
    expect(v).toMatchObject({ item: 'Data center ordinance (ZAC 1)', outcome: 'Passed, 7 to 0', movers: 'Moved by Mr. Way', meeting_href: '/meetings/video/abc?t=3111' })
    expect(w).toMatchObject({ outcome: 'Passed (no tally heard)', movers: null, meeting_href: '/meetings/video/def' })
  })
  it('opens an Open Publica vote on its own meeting page (#3217)', () => {
    const [v] = voteEvidence({ votes: [{ video_id: 'openpublica:6a5d54cd', item_title: 'Rezoning', result: 'passed', start_seconds: 600 }] })
    expect(v!.meeting_href).toBe('/meetings/openpublica/6a5d54cd?t=600')
  })
})

describe('Officials vs. public', () => {
  const d = resp({
    totals: counts({ divergent_meetings: 1, same_side_meetings: 1, both_sided_meetings: 3 }),
    areas: [area('01073', { divergent_meetings: 1, both_sided_meetings: 1 }), area('01001', { same_side_meetings: 1, both_sided_meetings: 1 }), area('01003', { both_sided_meetings: 1 })],
  })
  const paint = layerPaint(d, 'divergence', { subject: 'data centers', baseIds: ['01073', '01001', '01003'] })!
  it('orange where officials went against the public, grey where they took the same side, else the base', () => {
    expect(paint.fills.get('01073')).toBe(AGREE_COLORS.divergent)
    expect(paint.fills.get('01001')).toBe(AGREE_COLORS.same)
    expect(paint.fills.has('01003')).toBe(false)
    expect(paint.legend.map((l) => l.label)).toEqual(['Officials went against the public', 'Officials and the public on the same side', 'No meeting where both took a side'])
  })
  it('plain words for none, never and some', () => {
    const h = (c: Partial<ReadCounts>) => divergenceHeadline({ place: 'Alabama', subject: 'data centers', counts: counts(c), comparable: true })
    expect(h({})).toBe("We haven't read a meeting in Alabama where officials and the public both took a side on this question.")
    expect(h({ both_sided_meetings: 2, same_side_meetings: 1 })).toBe(
      'In the 2 meetings we read in Alabama where officials and the public both took a side, officials never went against the public; they took the same side in 1.',
    )
    expect(h({ both_sided_meetings: 4, divergent_meetings: 1 })).toBe('Officials went against the public in 1 of the 4 meetings we read in Alabama where officials and the public both took a side.')
    expect(divergenceAreaLine(counts({ both_sided_meetings: 1 }))).toBe('Officials and the public both took a side in 1 meeting here, but one of them spoke both ways.')
  })
  it('the left column row follows the layer', () => {
    const k = divergenceKpi('Alabama', counts({ both_sided_meetings: 2, same_side_meetings: 1 }))
    expect(k.cells!.map((c) => [c.label, c.value, c.color])).toEqual([
      ['officials against', 0, null],
      ['same side', 1, AGREE_COLORS.same],
      ['in all', 2, null],
    ])
  })
})

describe('layerPaint and the national stance', () => {
  it('draws nothing for Public comments and Survey (their own code draws them)', () => {
    expect(layerPaint(resp({}), 'public', { subject: 's' })).toBeNull()
    expect(layerPaint(resp({}), 'survey', { subject: 's' })).toBeNull()
    expect(layerPaint(null, 'votes', { subject: 's' })).toBeNull()
  })
  it('the national stance carries the layer line and never a side', () => {
    const d = resp({ area_level: 'state', state_code: null, areas: [area('AL', { votes_passed: 11, meetings_found: 95 })] })
    const st = layerStance(d, layerPaint(d, 'votes', { subject: 'data centers' })!)!
    expect(st).toHaveLength(1)
    expect(st[0]).toMatchObject({ state_code: 'AL', readingFill: null, speakers_for: 0, speakers_against: 0, readingNote: '11 votes on data centers passed and none failed here.' })
  })
})

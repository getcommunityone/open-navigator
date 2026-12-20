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
  votes_split: 0,
  votes_unanimous: 0,
  includes_openpublica: false,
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
  window: 'all',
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
    expect(votesAreaLine(area('x', { votes_passed: 2, votes: [{ video_id: 'v', source: 'reading' as const, result: 'passed' }, { video_id: 'v', source: 'reading' as const, result: 'passed' }, { video_id: 'w', source: 'reading' as const, result: 'continued' }] }), 'data centers')).toBe(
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
        { video_id: 'abc', source: 'reading' as const, item_title: 'Data center ordinance', citation: 'ZAC 1', ayes: 7, nays: 0, result: 'passed', start_seconds: 3111, motion_by: 'Mr. Way', jurisdiction_name: 'Decatur' },
        { video_id: 'def', source: 'reading' as const, item_title: 'Moratorium', result: 'passed', start_seconds: null },
      ],
    })
    expect(v).toMatchObject({ item: 'Data center ordinance (ZAC 1)', outcome: 'Passed', tally: '7 yes, 0 no', opposed: null, source_href: null, movers: 'Moved by Mr. Way', meeting_href: '/meetings/video/abc?t=3111' })
    expect(w).toMatchObject({ outcome: 'Passed', tally: 'Tally not recorded', opposed: null, movers: null, meeting_href: '/meetings/video/def' })
  })
  it('shows the roll call tally over the read and calls a vote nobody opposed a voice vote (#3311)', () => {
    const [roll, voice] = voteEvidence({
      votes: [
        { video_id: 'a', source: 'reading' as const, item_title: 'Zoning', ayes: 5, nays: 2, read_ayes: 7, read_nays: 0, tally_source: 'transcript' as const, result: 'passed' },
        { video_id: 'b', source: 'reading' as const, item_title: 'Moratorium', voice_vote_no_opposition: true, result: 'passed' },
      ],
    })
    expect(roll).toMatchObject({ tally: '5 yes, 2 no', tally_note: 'Counted from the roll call in the meeting video' })
    expect(voice).toMatchObject({ tally: 'Voice vote: no one opposed', tally_note: null })
  })
  it('opens an Open Publica vote on its own meeting page (#3217)', () => {
    const [v] = voteEvidence({ votes: [{ video_id: 'openpublica:6a5d54cd', source: 'openpublica' as const, item_title: 'Rezoning', result: 'passed', start_seconds: 600 }] })
    expect(v!.meeting_href).toBe('/meetings/openpublica/6a5d54cd?t=600')
  })
})

describe('Official votes: how officials voted (#3285)', () => {
  const ids = ['01073', '01001', '01003', '01005', '01007']
  const d = resp({
    totals: counts({ votes_passed: 4, votes_split: 1, votes_unanimous: 1, meetings_read: 9 }),
    areas: [
      area('01073', { votes_passed: 2, votes_split: 1, votes_unanimous: 1 }),
      area('01001', { votes_passed: 1, votes_unanimous: 1 }),
      area('01003', { votes_passed: 1 }),
      area('01005', { votes_failed: 1 }),
    ],
  })
  const paint = layerPaint(d, 'votes', { subject: 'data centers', baseIds: ids })!
  it('split wins over unanimous, unanimous over outcome; untallied areas keep the outcome colour', () => {
    expect(paint.fills.get('01073')).toBe(VOTE_COLORS.split)
    expect(paint.fills.get('01001')).toBe(VOTE_COLORS.unanimous)
    expect(paint.fills.get('01003')).toBe(VOTE_COLORS.passed)
    expect(paint.fills.get('01005')).toBe(VOTE_COLORS.failed)
  })
  it('the new colours are not the stance, meetings or outcome colours', () => {
    const others = [BOX_COLORS.for, BOX_COLORS.against, BOX_COLORS.neutral, BOX_COLORS.meetings, VOTE_COLORS.passed, VOTE_COLORS.failed, VOTE_COLORS.mixed]
    expect(others).not.toContain(VOTE_COLORS.split)
    expect(others).not.toContain(VOTE_COLORS.unanimous)
  })
  it('keys only colours drawn', () => {
    expect(paint.legend.map((l) => l.label)).toEqual(['Officials split (at least one no)', 'Officials unanimous', 'Votes passed', 'Votes failed', 'No vote read'])
    const onlyTallied = layerPaint(resp({ areas: [area('01073', { votes_passed: 1, votes_unanimous: 1 })] }), 'votes', { subject: 'data centers', baseIds: ['01073'] })!
    expect(onlyTallied.legend.map((l) => l.label)).toEqual(['Officials unanimous'])
  })
  it('leads with how officials voted, with the no-tally count and the moratorium caveat behind the info', () => {
    expect(votesHeadline({ place: 'Alabama', subject: 'data centers', counts: counts({ votes_passed: 4, votes_split: 1, votes_unanimous: 3 }) })).toBe('In Alabama, officials split on 1 of 4 votes on data centers with a recorded tally.')
    const basis = votesBasis({ place: 'Alabama', subject: 'data centers', counts: counts({ votes_passed: 6, votes_split: 1, votes_unanimous: 3 }) })
    expect(basis).toContain('2 votes of the 6 that passed or failed have no recorded tally')
    expect(basis).toContain('A no on a moratorium is not a no on data centers')
    expect(basis).toContain('Passed is not a side')
  })
  it('the row adds split and unanimous counts only where a tally exists', () => {
    const k = votesKpi('Alabama', counts({ votes_passed: 4, votes_split: 1, votes_unanimous: 3 }), 'data centers')
    expect(k.cells!.slice(2).map((c) => [c.label, c.value, c.color])).toEqual([['split', 1, VOTE_COLORS.split], ['unanimous', 3, VOTE_COLORS.unanimous]])
    expect(votesKpi('Alabama', counts({ votes_passed: 4 }), 'data centers').cells).toHaveLength(2)
  })
  it('the card shows the tally, who voted no, and the source link for Open Publica', () => {
    const [a, b, c, e] = voteEvidence({
      votes: [
        { video_id: 'openpublica:x1', source: 'openpublica', item_title: 'Suspension', result: 'passed', ayes: 8, nays: 1, members_opposed: ['Councilor Williams'], meeting_url: 'https://example.org/m/1' },
        { video_id: 'v1', source: 'reading', result: 'passed' },
        { video_id: 'openpublica:x2', source: 'openpublica', result: 'passed', members_opposed: ['Councilor Williams', 'Mr. Lee'], meeting_url: 'javascript:alert(1)' },
        { video_id: 'openpublica:x3', source: 'openpublica', result: 'passed', ayes: 5, nays: 0, members_opposed: [] },
      ],
    })
    expect(a).toMatchObject({ tally: '8 yes, 1 no', opposed: 'Councilor Williams', source_href: 'https://example.org/m/1' })
    expect(b).toMatchObject({ tally: 'Tally not recorded', opposed: null, source_href: null })
    expect(c).toMatchObject({ tally: 'Tally not recorded', opposed: 'Councilor Williams, Mr. Lee', source_href: null })
    expect(e).toMatchObject({ tally: '5 yes, 0 no', opposed: null })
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

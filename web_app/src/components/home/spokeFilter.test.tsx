import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import type { ReactElement, ReactNode } from 'react'
import { isValidElement } from 'react'
import type { ReadArea, ReadCounts, ReadQuote, TopicQuestionReadings } from '../../api/questionReadings'
import SidesKpiRow from './SidesKpiRow'
import ReadsSummary from './ReadsSummary'
import { spokePaint } from './compareLayers'
import { withMapState } from '../../utils/mapDrill'
import { readingColor } from './readingKey'
import {
  SPOKE_LIST_LIMIT,
  activeSpoke,
  clockOf,
  parseSpoke,
  sidesKpi,
  spokeHeadline,
  spokeList,
  spokePassages,
  spokeQuotes,
  spokeStateQuotes,
  spokeWithin,
  sidesFirstQuotes,
  withSpokeControl,
  writeSpoke,
  type SpokeControl,
} from './questionReads'

// Test stand-ins shaped like the API, not warehouse figures.
const counts = (o: Partial<ReadCounts>): ReadCounts => ({
  meetings_read: 3, meetings_found: 3, public_for: 0, public_against: 0, public_both: 0, public_speakers_for: 0, public_speakers_against: 0,
  official_speakers_for: 0, official_speakers_against: 0, divergent_meetings: 0, same_side_meetings: 0, both_sided_meetings: 0,
  votes_split: 0, votes_unanimous: 0, includes_openpublica: false, ...o,
})
const q = (o: Partial<ReadQuote> = {}): ReadQuote => ({ proposition_slug: 'p', quote: 'q', side: 'against', speaker_group: 'public', video_id: 'AqiDrz7i1Mg', start_seconds: 75, speaker_display: 'Ann B.', jurisdiction_name: 'Testville', ...o })
const area = (id: string, o: Partial<ReadCounts>, quotes: ReadQuote[] = []): ReadArea => ({ ...counts(o), area_id: id, name: id, governments: [], quotes }) as ReadArea
const resp = (o: Partial<TopicQuestionReadings>): TopicQuestionReadings =>
  ({ topic_id: 1, topic_slug: 't', state_code: null, state: null, area_level: 'county', available: true, question: 'q1', question_label: null, default_reason: 'explicit', sides_comparable: true, questions: [], totals: counts({}), unplaced: counts({}), areas: [], loaded_at: null, ...o }) as TopicQuestionReadings

const counties = resp({
  areas: [
    area('01001', { public_speakers_against: 4 }, [q({ quote: 'no to it' }), q({ side: 'for', quote: 'yes please' }), q({ speaker_group: 'official', quote: 'official words' })]),
    area('01003', { public_speakers_for: 2 }, [q({ side: 'for', quote: 'for it' })]),
    area('01005', {}),
  ],
})

describe('the spoke parameter (#3307)', () => {
  it('reads for and against only, and writes and clears it in the URL', () => {
    expect(parseSpoke(new URLSearchParams('spoke=against'))).toBe('against')
    expect(parseSpoke(new URLSearchParams('spoke=for'))).toBe('for')
    expect(parseSpoke(new URLSearchParams('spoke=x'))).toBeNull()
    expect(parseSpoke(new URLSearchParams(''))).toBeNull()
    expect(writeSpoke(new URLSearchParams('a=1'), 'against').toString()).toBe('a=1&spoke=against')
    expect(writeSpoke(new URLSearchParams('a=1&spoke=for'), null).toString()).toBe('a=1')
  })
  it('survives a drill from the national map into a state', () => {
    expect(withMapState(new URLSearchParams('spoke=against'), 'al').get('spoke')).toBe('against')
  })
  it('is ignored under All questions and off the Comments layer, so no filter is drawn there', () => {
    expect(activeSpoke('against', { comparable: true, layer: 'public' })).toBe('against')
    expect(activeSpoke('against', { comparable: false, layer: 'public' })).toBeNull()
    expect(activeSpoke('against', { comparable: true, layer: 'votes' })).toBeNull()
    expect(activeSpoke('against', { comparable: true, layer: 'divergence' })).toBeNull()
    expect(activeSpoke(null, { comparable: true, layer: 'public' })).toBeNull()
  })
})

describe('the filtered fill and key (#3307)', () => {
  const ids = ['01001', '01003', '01005']
  it('draws one flat full colour where someone spoke that way, every other place plain, no ramp', () => {
    const p = spokePaint(counties, 'against', { subject: 'x', restrict: false, baseIds: ids, base: '#eee' })!
    expect(p.layer).toBe('spoke')
    expect([...p.fills.keys()]).toEqual(['01001'])
    expect(p.fills.get('01001')).toBe(readingColor('against', false, false))
    expect(p.legend.map((l) => l.label)).toEqual(['People spoke against it here', 'No one spoke against it'])
    expect(p.legend[0]!.color).toBe(readingColor('against', false, false))
    expect(p.legend[1]!.color).toBe('#eee')
    const f = spokePaint(counties, 'for', { subject: 'x', restrict: true, baseIds: ids })!
    expect(f.fills.get('01003')).toBe(readingColor('for', false, true))
  })
  it('names a colour only where it is drawn', () => {
    const none = spokePaint(counties, 'against', { subject: 'x', restrict: false, baseIds: ['01005'] })!
    expect(none.legend.map((l) => l.key)).toEqual(['spoke-none'])
    const all = spokePaint(counties, 'against', { subject: 'x', restrict: false, baseIds: ['01001'] })!
    expect(all.legend.map((l) => l.key)).toEqual(['spoke-against'])
  })
  it('says the filter in plain words with the number of places', () => {
    const p = spokePaint(counties, 'against', { subject: 'x', restrict: false, baseIds: ids })!
    expect(p.headline('Alabama', counties.totals)).toBe('People spoke against it in 1 Alabama county.')
    expect(spokeHeadline({ side: 'against', place: 'Alabama', level: 'county', count: 9 })).toBe('People spoke against it in 9 Alabama counties.')
    expect(spokeHeadline({ side: 'for', place: 'the 3 states we read', level: 'state', count: 3 })).toBe('People spoke for it in 3 states.')
    expect(spokeHeadline({ side: 'for', place: 'Alabama', level: 'county', count: 0 })).toContain('No one spoke for it')
    expect(p.basis('Alabama', null)).toContain('doesn\'t say how many people spoke')
  })
  it('is null where sides are not comparable', () => {
    expect(spokePaint({ ...counties, sides_comparable: false }, 'against', { subject: 'x', restrict: false })).toBeNull()
  })
  it('the headline gets a chip with a clear button', () => {
    const clear = vi.fn()
    const html = renderToStaticMarkup(<ReadsSummary text="t" basis="b" spoke="against" onSpoke={clear} />)
    expect(html).toContain('data-spoke-filter="against"')
    expect(html).toContain('aria-label="Show everyone"')
    expect(renderToStaticMarkup(<ReadsSummary text="t" basis="b" />)).not.toContain('data-spoke-filter')
  })
})

describe('the filtered quote steps (#3307)', () => {
  it("keeps only that side's quotes from the public", () => {
    expect(spokeQuotes(counties.areas, 'against').map((x) => x.quote)).toEqual(['no to it'])
    expect(spokePassages(counties.areas[0], 'for').map((x) => x.excerpt)).toEqual(['yes please'])
    expect(spokePassages(undefined, 'for')).toEqual([])
  })
  it("builds the national map's cards from each state's own reads", () => {
    const states = resp({ area_level: 'state', areas: [area('AL', { public_speakers_against: 3 }, [q({ quote: 'a' }), q({ side: 'for', quote: 'b' })]), area('GA', {})] })
    const m = spokeStateQuotes(states, 'against')
    expect([...m.keys()]).toEqual(['AL'])
    expect(m.get('AL')!.map((x) => [x.text, x.side, x.speakerName, x.videoId, x.startSeconds])).toEqual([['a', 'against', 'Ann B.', 'AqiDrz7i1Mg', 75]])
    expect(spokeStateQuotes(counties, 'against').size).toBe(0)
  })
})

describe('the drill-down list (#3307)', () => {
  const many = Array.from({ length: 7 }, (_, i) => q({ quote: `quote ${i}` }))
  it('shows at most five and says how many were checked and how many people spoke', () => {
    const l = spokeList(many, 'against', 48)!
    expect(SPOKE_LIST_LIMIT).toBe(5)
    expect(l.heading).toBe('What people who spoke against said')
    expect(l.items.map((i) => i.quote)).toEqual(['quote 0', 'quote 1', 'quote 2', 'quote 3', 'quote 4'])
    expect(l.line).toBe('5 of the 7 quotes we checked · 48 people spoke against')
  })
  it('does not claim "5 of" when fewer are held, and says a single person', () => {
    expect(spokeList(many.slice(0, 2), 'for', 1)!.line).toBe('2 quotes we checked · 1 person spoke for')
  })
  it('a quote without a video_id has no link; one with it opens our meeting page at the second', () => {
    const l = spokeList([q({ video_id: '', start_seconds: 3 }), q({ video_id: 'AqiDrz7i1Mg', start_seconds: 75 }), q({ start_seconds: null })], 'against', null)!
    expect(l.items[0]!.href).toBeNull()
    expect(l.items[1]!.href).toBe('/meetings/video/AqiDrz7i1Mg?t=75')
    expect(l.items[1]!.linkText).toBe('Open the meeting at 1:15 →')
    expect(l.items[2]!.linkText).toBe('Open the meeting →')
    expect(l.items[1]!.speaker).toBe('Ann B.')
    expect(l.items[1]!.place).toBe('Testville')
    expect(l.line).toBe('3 quotes we checked')
    expect(clockOf(3725)).toBe('1:02:05')
  })
  it('has nothing to list when no quote and no speaker is held', () => {
    expect(spokeList([], 'against', null)).toBeNull()
    expect(spokeList([], 'against', 4)!.items).toEqual([])
  })
})

// Test stand-ins, not warehouse figures.
const row = (o: { restrict?: boolean } = {}) =>
  sidesKpi({ place: 'Testland', counts: counts({ public_speakers_against: 48, public_speakers_for: 10, public_against: 2 }), comparable: true, restrict: o.restrict ?? false })
const ctl = (spoke: 'for' | 'against' | null, onSpoke = vi.fn()): SpokeControl => ({ spoke, onSpoke, quotes: [q({ quote: 'no to it' }), q({ side: 'for', quote: 'yes please' }), q({ speaker_group: 'official', quote: 'boss' })] })

const findButtons = (n: ReactNode, out: ReactElement<{ 'data-side'?: string; onClick?: () => void }>[] = []): ReactElement<{ 'data-side'?: string; onClick?: () => void }>[] => {
  if (Array.isArray(n)) n.forEach((c) => findButtons(c, out))
  else if (isValidElement(n)) {
    const props = n.props as { children?: ReactNode; onClick?: () => void }
    if (n.type === 'button') out.push(n as never)
    findButtons(props.children, out)
  }
  return out
}

describe('the two counts as toggles (#3307)', () => {
  it('are buttons with aria-pressed on the Comments row', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={withSpokeControl(row(), ctl(null))} />)
    expect(html).toMatch(/<button[^>]*aria-pressed="false"[^>]*data-side="against"/)
    expect(html).toMatch(/<button[^>]*aria-pressed="false"[^>]*data-side="for"/)
    expect(html).not.toContain('data-spoke-quotes')
    const on = renderToStaticMarkup(<SidesKpiRow sides={withSpokeControl(row(), ctl('against'))} />)
    expect(on).toMatch(/aria-pressed="true"[^>]*data-side="against"/)
    expect(on).toMatch(/aria-pressed="false"[^>]*data-side="for"/)
  })
  it('click sets the side; clicking the pressed one clears it', () => {
    const set = vi.fn()
    const buttons = findButtons(SidesKpiRow({ sides: withSpokeControl(row(), ctl(null, set)) }))
    buttons.find((b) => b.props['data-side'] === 'against')!.props.onClick!()
    expect(set).toHaveBeenLastCalledWith('against')
    const clear = vi.fn()
    const pressed = findButtons(SidesKpiRow({ sides: withSpokeControl(row(), ctl('for', clear)) }))
    pressed.find((b) => b.props['data-side'] === 'for')!.props.onClick!()
    expect(clear).toHaveBeenLastCalledWith(null)
  })
  it('lists only the pressed side\'s public quotes under the row, with the honest line, and keeps the rows', () => {
    const html = renderToStaticMarkup(<SidesKpiRow sides={withSpokeControl(row(), ctl('against'))} />)
    expect(html).toContain('data-spoke-quotes="against"')
    expect(html).toContain('What people who spoke against said')
    expect(html).toContain('no to it')
    expect(html).not.toContain('yes please')
    expect(html).not.toContain('boss')
    expect(html).toContain('href="/meetings/video/AqiDrz7i1Mg?t=75"')
    expect(html).toContain('Open the meeting at 1:15')
    expect(html).toContain('1 quote we checked · 48 people spoke against')
    expect(html).toContain('data-sides-kpi')
    expect(html).toMatch(/data-side="for"[^>]*>.*>10</)
  })
  it('has no toggle without a control, on votes and divergence cells, or under All questions', () => {
    expect(renderToStaticMarkup(<SidesKpiRow sides={row()} />)).not.toContain('aria-pressed')
    const cells = { ...row()!, cells: [{ key: 'passed', value: 3, label: 'passed', color: '#111' }] }
    expect(renderToStaticMarkup(<SidesKpiRow sides={withSpokeControl(cells, ctl('against'))} />)).not.toContain('aria-pressed')
    expect(withSpokeControl(cells, ctl(null))!.spokeControl).toBeUndefined()
    const all = sidesKpi({ place: 'Testland', counts: counts({}), comparable: false, restrict: false })
    expect(withSpokeControl(all, ctl(null))).toBeNull()
    expect(renderToStaticMarkup(<SidesKpiRow sides={all} />)).toBe('')
  })
})

describe('sidesFirstQuotes (#3524)', () => {
  const caption = (place: string) => ({ place, text: 'a caption passage', date: null, meeting: null, url: null })
  const states = resp({
    area_level: 'state',
    areas: [
      area('AL', { public_speakers_against: 2, public_speakers_for: 1 }, [
        q({ quote: 'no one', speaker_display: 'Ann B.' }),
        q({ quote: 'no two' }),
        q({ side: 'for', quote: 'yes one' }),
        q({ speaker_group: 'official', quote: 'official words' }),
      ]),
      area('TN', {}),
    ],
  })
  const base = new Map([
    ['AL', [caption('Huntsville, AL')]],
    ['TN', [caption('Memphis, TN')]],
  ])
  it("puts a read state's public sides first, against and for in turn, then its caption passages", () => {
    const al = sidesFirstQuotes(states, base)!.get('AL')!
    expect(al.map((x) => x.text)).toEqual(['no one', 'yes one', 'no two', 'a caption passage'])
    expect(al[0]).toMatchObject({ side: 'against', speakerName: 'Ann B.', videoId: 'AqiDrz7i1Mg', startSeconds: 75 })
  })
  it('keeps a state with no read side on its caption passages', () => {
    expect(sidesFirstQuotes(states, base)!.get('TN')!.map((x) => x.place)).toEqual(['Memphis, TN'])
  })
  it('leaves the quotes alone with no reads, under All questions, or on a county map', () => {
    expect(sidesFirstQuotes(null, base)).toBe(base)
    expect(sidesFirstQuotes({ ...states, sides_comparable: false }, base)).toBe(base)
    expect(sidesFirstQuotes({ ...states, area_level: 'county' }, base)).toBe(base)
  })
})

// #3530: a side nobody here spoke on (carried in the URL from another topic) is not applied, so the map is never blank.
describe('spokeWithin', () => {
  const healthLike = resp({ area_level: 'state', areas: [area('MA', { public_for: 1, public_speakers_for: 2 }), area('AL', { meetings_read: 21 })] })
  it('drops a side nobody spoke on, keeps one somebody did', () => {
    expect(spokeWithin('against', healthLike)).toBeNull()
    expect(spokeWithin('for', healthLike)).toBe('for')
  })
  it('keeps the side as asked while the reads are loading, and stays off when none was asked', () => {
    expect(spokeWithin('against', null)).toBe('against')
    expect(spokeWithin(null, healthLike)).toBeNull()
  })
  it('says so on the summary line with a clear button, and draws no filter chip', () => {
    const html = renderToStaticMarkup(<ReadsSummary text="t" basis="b" spoke={null} unmatched="against" onSpoke={() => {}} />)
    expect(html).toContain('data-spoke-unmatched="against"')
    expect(html).toContain('No one here spoke against it, so the map shows everyone')
    expect(html).toContain('aria-label="Clear the filter"')
    expect(html).not.toContain('data-spoke-filter')
  })
  it('shows no note where the filter matched', () => {
    const html = renderToStaticMarkup(<ReadsSummary text="t" basis="b" spoke="against" unmatched={null} onSpoke={() => {}} />)
    expect(html).not.toContain('data-spoke-unmatched')
    expect(html).toContain('data-spoke-filter="against"')
  })
})

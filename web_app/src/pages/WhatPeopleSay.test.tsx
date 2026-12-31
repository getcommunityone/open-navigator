import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { DataCenterCommentMetrics } from '../api/dataCenters'
import type { TopicQuotes } from '../api/meetingQuotes'
import type { TopicQuestionReadings } from '../api/questionReadings'
import MeetingFigures from '../components/explorer/MeetingFigures'
import { commentMetricsQuery } from '../components/home/HomeQuotes'
import { SayMeetingsView } from '../components/say/SayMeetings'
import { commentMetricsLine } from '../components/stance/CommentMetricsBlock'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import WhatPeopleSay from './WhatPeopleSay'

// Test values only: none of this is served.
const metrics = {
  year: '2026', comments: 1234, meetings: 56, governments: 7,
  concerns: [{ key: 'noise', label: 'Test noise', count: 321, share: 0.26 }, { key: 'water', label: 'Test water', count: 45, share: 0.04 }],
  companies: [{ key: 'co', label: 'Test Co', count: 12, share: 0.01 }],
} as unknown as DataCenterCommentMetrics

const SITE = 'test.site'
const TAX = 'test.tax'
const reads = {
  available: true, question: SITE, question_label: 'allow it at the proposed place (or district)',
  questions: [
    { slug: SITE, label: 'allow it at the proposed place (or district)', for_label: 'For building it here', against_label: 'Against building it here' },
    { slug: TAX, label: 'give it a tax break', for_label: 'Supports the tax break', against_label: 'Against the tax break' },
  ],
  sided_by_question: { [SITE]: 131, [TAX]: 6 },
  sides_by_question: { [SITE]: { public_for: 31, public_both: 17, public_against: 83, governments: 44 }, [TAX]: { public_for: 1, public_both: 0, public_against: 5, governments: 4 } },
  totals: { meetings_read: 1449, public_for: 31, public_against: 83, public_both: 17, public_speakers_for: 60, public_speakers_against: 150, includes_openpublica: true },
  areas: [],
} as unknown as TopicQuestionReadings

const said = (n: number, side: 'for' | 'against', label: string) => ({
  meeting_reading_side_id: `side-${n}`, quote: `Test quote number ${n} about the test site.`, side, side_label: label, jurisdiction_id: 'testville_0100001',
  jurisdiction_name: 'Testville', state_code: 'AL', meeting_date: '2026-12-07', video_id: `abcdefghi${String(n).padStart(2, '0')}`, start_seconds: 400 + n,
})
const quotes: TopicQuotes = {
  topic_slug: 'data-centers', topic_name: 'Data centers', state_code: null, state: null, reason: null,
  questions: [
    {
      proposition_slug: SITE, label: 'allow it at the proposed place (or district)', for_label: 'For building it here', against_label: 'Against building it here', for_total: 1, against_total: 5,
      for_quotes: [said(1, 'for', 'For building it here')], against_quotes: [2, 3, 4, 5, 6].map((n) => said(n, 'against', 'Against building it here')),
    },
    { proposition_slug: TAX, label: 'give it a tax break', for_label: 'Supports the tax break', against_label: 'Against the tax break', for_total: 0, against_total: 1, for_quotes: [], against_quotes: [said(7, 'against', 'Against the tax break')] },
  ],
}

const draw = (o: { search?: string; topic?: string; state?: string; metrics?: unknown; reads?: unknown; quotes?: unknown; place?: [string[], unknown] } = {}) => {
  const client = new QueryClient()
  const topic = o.topic ?? 'data-centers'
  const state = o.state ?? ''
  if (o.metrics) client.setQueryData(commentMetricsQuery(state || null).queryKey, o.metrics as DataCenterCommentMetrics)
  if (o.reads) client.setQueryData(['meeting-topic-reads', topic, state, ''], o.reads)
  if (o.quotes) client.setQueryData(['say-quotes', topic, state, 12], o.quotes)
  if (o.place) client.setQueryData(['place', ...o.place[0]], o.place[1])
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[`/what-people-say${o.search ?? ''}`]}>
        <WhatPeopleSay />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}
const all = { metrics, reads, quotes }
const part = (html: string, id: string) => {
  const from = html.indexOf(`data-testid="${id}"`)
  expect(from, id).toBeGreaterThan(-1)
  return html.slice(from)
}
const text = (html: string) => html.split(/<[^>]*>/).join('').replace(/&#x27;/g, "'").replace(/\s+/g, ' ')

describe('/what-people-say (#5567)', () => {
  const html = draw(all)

  it('has every part, one h1, and the neutral line', () => {
    for (const id of ['wps-topic', 'wps-place', 'wps-counts', 'wps-quotes', 'wps-concerns', 'wps-sides', 'wps-companies']) part(html, id)
    expect(html.match(/<h1/g)).toHaveLength(1)
    expect(text(html)).toContain(NEUTRAL_LINE)
  })

  it('says the topic and place that are picked, and no other', () => {
    expect(text(part(html, 'wps-scope'))).toMatch(/^[^>]*>Data centers · National/)
    const ga = draw({ ...all, search: '?topic=short-term-rentals&state=GA', topic: 'short-term-rentals', state: 'GA' })
    expect(ga).toContain('Short-term rentals · Georgia')
    expect(ga).not.toContain('National')
    expect(ga).toMatch(/<option value="GA" selected="">Georgia<\/option>/)
    expect(ga.match(/aria-current="page"[^>]*>([^<]*)</g)?.join()).toContain('Short-term rentals')
    // Another topic keeps the place, and another place keeps the topic.
    expect(ga).toContain('href="/what-people-say?topic=traffic-safety&amp;state=GA"')
  })

  it('shows the whole state, and says so, for a town we have no record of', () => {
    const town = draw({ ...all, search: '?state=GA&city=Testville', state: 'GA', place: [['by-name', 'GA', 'Testville'], null] })
    expect(text(town)).toContain('We have no record of Testville, so this page shows all of Georgia.')
    // The town goes on to the next topic.
    expect(town).toContain('href="/what-people-say?topic=traffic-safety&amp;state=GA&amp;city=Testville"')
  })

  it('keeps the place list, and the keyboard on it, when another state is chosen', () => {
    // Pressed in a browser for the review: a key on <Body> rebuilt the list and dropped the focus to the top of the page.
    const src = readFileSync(new URL('./WhatPeopleSay.tsx', import.meta.url), 'utf8')
    expect(src).toContain('<Body s={s} />')
    // What was opened for one topic and place still closes with it.
    for (const part of ['Subjects', 'SaySides', 'SayQuotes', 'SayBars']) expect(src).toContain(`<${part} key={at}`)
  })
})

describe('the counts are the topic page’s and the map’s (#5103)', () => {
  const html = draw(all)

  it('prints the speakers and governments the topic page prints, from the same answer', () => {
    const counts = text(part(html, 'wps-counts'))
    const topicPage = commentMetricsLine(metrics, {} as Parameters<typeof commentMetricsLine>[1], 2026)!
    expect(topicPage).toBe('1,234 speakers at 7 local governments in 2026')
    expect(counts).toContain('1,234 speakers at 56 meetings of 7 local governments in 2026.')
  })

  it('asks under the topic page’s own key, and the Maps page’s', () => {
    const src = (f: string) => readFileSync(new URL(f, import.meta.url), 'utf8')
    expect(src('../components/stance/CommentMetricsBlock.tsx')).toContain("queryKey: ['dc-comment-metrics', year, scope.stateCode ?? 'national', scope.city ?? '']")
    expect(src('../components/explorer/MeetingTopicView.tsx')).toContain("queryKey: ['meeting-topic-reads', topic.slug, mapState ?? '', question ?? '']")
    expect(commentMetricsQuery('GA').queryKey).toEqual(['dc-comment-metrics', 2026, 'GA', ''])
  })

  it('prints the meetings for, against and both ways that the Maps page prints', () => {
    const map = renderToStaticMarkup(<MeetingFigures cameUp={null} totals={reads.totals} measure="for" onMeasure={() => {}} />)
    const figure = (id: string) => map.match(new RegExp(`data-measure="${id}".*?tabular-nums[^>]*>([^<]*)<`))![1]
    const row = text(part(html, 'wps-side-row'))
    expect(row).toContain(`${figure('for')} For building it here`)
    expect(row).toContain(`${figure('both')} Both sides`)
    expect(row).toContain(`${figure('against')} Against building it here`)
    expect(text(part(html, 'wps-sides'))).toContain('From the 1,449 meetings we’ve read on data centers')
    expect(text(map)).toContain('From the 1,449 meetings')
  })

  it('says why the sides chart and the top line give different meetings, only where they count different things', () => {
    const dc = text(part(html, 'wps-sides'))
    expect(dc).toContain('They are from every year, and some were read by Open Publica. The line at the top of the page is 2026 only, from the captions of our own recordings')
    const own = { ...reads, totals: { ...reads.totals, includes_openpublica: false } }
    expect(text(part(draw({ metrics, reads: own, quotes }), 'wps-sides'))).toContain('They are from every year. The line at the top')
    expect(text(draw({ reads, quotes, search: '?topic=short-term-rentals', topic: 'short-term-rentals' }))).not.toContain('The line at the top')
  })

  it('counts the speakers who took a side on a topic whose comments we have not sorted, and says on what', () => {
    const str = text(part(draw({ reads, quotes, search: '?topic=short-term-rentals', topic: 'short-term-rentals' }), 'wps-counts'))
    expect(str).toContain('210 speakers who took a side at 131 meetings of 44 local governments.')
    expect(str).toContain('On one question: Allow it at the proposed place?')
  })
})

describe('the quotes', () => {
  const html = part(draw(all), 'wps-quotes')
  const items = html.split('data-testid="wps-quote"').slice(1)

  it('shows both sides of a question side by side, the same way, and at most three each to start', () => {
    const [first] = html.split('data-testid="wps-question"').slice(1)
    const sides = first!.split('data-testid="wps-side"').slice(1)
    expect(sides.map((s) => s.split('data-testid="wps-quote"').length - 1)).toEqual([1, 3])
    expect(text(sides[0]!)).toContain('For building it here · 1 quote')
    expect(text(sides[1]!)).toContain('Against building it here · 5 quotes')
    expect(first).toContain('Show more quotes')
  })

  it('says so when we have one side only', () => {
    const second = html.split('data-testid="wps-question"')[2]!
    expect(text(second)).toContain('Supports the tax break · no quotes')
    expect(text(second)).toContain('We only have quotes from the other side of this question here.')
    expect(second.split('data-testid="wps-quote"').length - 1).toBe(1)
  })

  it('gives each quote its side, our meeting page at its second, and its own report button', () => {
    expect(items).toHaveLength(5)
    for (const i of items) {
      expect(i).toMatch(/data-testid="wps-quote-side">(For building it here|Against building it here|Against the tax break)</)
      expect(i).toContain('data-report-type="transcript"')
    }
    expect(items[0]).toContain('href="/meetings/video/abcdefghi01?t=401"')
    expect(text(items[0]!)).toContain('Hear it at 6:41')
    expect(html).not.toContain('target="_blank"')
  })

  it('never names a speaker, even when an answer carries a name', () => {
    const named = { ...quotes, questions: [{ ...quotes.questions[0]!, for_quotes: [{ ...said(1, 'for', 'For building it here'), speaker_display: 'Pat Q.' }] }] }
    expect(draw({ ...all, quotes: named })).not.toContain('Pat Q.')
  })
})

describe('the charts', () => {
  it('each has a title from the data and a key', () => {
    const html = draw(all)
    const frames = html.split('data-chart-frame=""').slice(1)
    expect(frames).toHaveLength(3)
    for (const f of frames) expect(f).toContain('data-chart-legend=""')
    expect(text(html)).toContain('Test noise came up most: 321 of 1,234 speakers in 2026')
    expect(text(html)).toContain('At 83 of 131 meetings, public speakers who took a side all took the same one: “Against building it here”')
    expect(text(html)).toContain('this isn’t a poll')
  })

  it('draws no bar for a question with fewer than 20 meetings, or a place where we read fewer than 20', () => {
    const html = draw(all)
    expect(html.split('data-testid="wps-side-row"').slice(1).map((r) => r.includes('data-testid="wps-side-bar"'))).toEqual([true, false])
    const bar = 'bg-stone-100'
    expect(part(html, 'wps-concern-bars')).toContain(bar)
    expect(part(draw({ ...all, metrics: { ...metrics, meetings: 19 } }), 'wps-concern-bars').split('</ul>')[0]).not.toContain(bar)
  })

  it('each subject is a button that opens its meetings', () => {
    const list = part(draw(all), 'wps-concern-bars').split('</ul>')[0]!
    expect(list.match(/<button type="button" aria-expanded="false"/g)).toHaveLength(2)
    expect(text(list)).toContain('321 speakers. See the meetings.')
  })
})

describe('the meetings behind a subject', () => {
  const meeting = (n: number, start: number | null) => ({ video_id: `abcdefghi${String(n).padStart(2, '0')}`, jurisdiction_name: 'Testville', state_code: 'AL', meeting_date: '2026-12-07', speakers: 3, speakers_total: 8, start_seconds: start })
  const view = (n: number, start: number | null = 330.6) =>
    renderToStaticMarkup(
      <MemoryRouter>
        <SayMeetingsView data={{ label: 'Test noise', total_speakers: 12, total_meetings: n, limit: 50, offset: 0, items: Array.from({ length: n }, (_, i) => meeting(i, start)) } as unknown as Parameters<typeof SayMeetingsView>[0]['data']} />
      </MemoryRouter>,
    )
  it('gives the place, how many of the speakers, and where to hear one', () => {
    const html = view(8)
    expect(text(html)).toContain('Test noise: 12 speakers at 8 meetings.')
    expect(text(html)).toContain('Testville, ALDec 7, 2026 · 3 of 8 speakersHear one at 5:30')
    expect(html).toContain('href="/meetings/video/abcdefghi00?t=330"')
    expect(html.match(/<li/g)).toHaveLength(6)
    expect(html).toContain('Show 2 more meetings')
  })
  it('opens the meeting, not a moment, when no moment may be linked', () => {
    const html = view(1, null)
    expect(html).toContain('href="/meetings/video/abcdefghi00"')
    expect(text(html)).toContain('Open the meeting')
    expect(text(html)).not.toContain('Hear one at')
  })
})

describe('when there is nothing, or nothing yet', () => {
  it('says so in plain words, with no made-up number', () => {
    const none = draw({
      metrics: { ...metrics, comments: 0, meetings: 0, governments: 0, concerns: [], companies: [] },
      reads: { ...reads, sides_by_question: {}, sided_by_question: {}, totals: { meetings_read: 0 } },
      quotes: { ...quotes, questions: [], reason: 'no quotes yet' }, search: '?state=WY', state: 'WY',
    })
    expect(text(none)).toContain('We don’t have any speakers on data centers in Wyoming on record yet.')
    expect(text(none)).toContain('We haven’t read a meeting on data centers here yet.')
    expect(text(none)).toContain('We don’t have a quote we can show on data centers in Wyoming yet.')
    expect(none).toContain('See every state')
    expect(none).not.toContain('data-chart-frame')
  })
  it('says which topics we have not sorted what people bring up on', () => {
    expect(text(part(draw({ reads, quotes, search: '?topic=traffic-safety', topic: 'traffic-safety' }), 'wps-concerns'))).toContain('We haven’t sorted what people bring up on this topic yet.')
  })
  it('holds each part’s place while it loads', () => {
    expect(draw().match(/data-loading/g)!.length).toBeGreaterThanOrEqual(3)
  })
})

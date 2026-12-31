// @vitest-environment node
// /what-people-say on a town (#5831): the same count as Home's card, every part held to the town's own governments, and the state
// never in its place. Every figure here is a test stand-in.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const get = vi.hoisted(() => vi.fn<(path: string, o?: { params?: Record<string, string> }) => Promise<{ data: object }>>(async () => ({ data: {} })))
vi.mock('../lib/api', () => ({ default: { get } }))

import { fetchDataCenterCommentMeetings } from '../api/dataCenters'
import { fetchTopicQuotes } from '../api/meetingQuotes'
import { fetchTopicTownSides } from '../api/questionReadings'
import { commentMetricsQuery } from '../components/home/HomeQuotes'
import HomeTalking from '../components/home/HomeTalking'
import WhatPeopleSay from './WhatPeopleSay'

const ID = 'testville_0100001'
const town = {
  jurisdiction_id: ID, name: 'Testville', state_code: 'AL', state: 'Alabama',
  governments: [
    { jurisdiction_id: ID, name: 'Testville', jurisdiction_type: 'city' },
    { jurisdiction_id: 'test_01001', name: 'Test County', jurisdiction_type: 'county' },
    { jurisdiction_id: 'a', name: 'Test City Schools', jurisdiction_type: 'school_district' },
    { jurisdiction_id: 'b', name: 'Test County Schools', jurisdiction_type: 'school_district' },
  ],
}
const record = { jurisdiction_id: ID, name: 'Testville', state_code: 'AL' }
const subjects = { concerns: [{ key: 'noise', label: 'Test noise', count: 4 }], companies: [{ key: 'co', label: 'Test Co', count: 2 }] }
const metrics = { year: '2026', comments: 10, meetings: 2, governments: 1, town, ...subjects }
const noComments = { ...metrics, comments: 0, meetings: 0, governments: 0, concerns: [], companies: [] }
const state = { year: '2026', comments: 51, meetings: 6, governments: 3, ...subjects }
const SITE = 'test.site'
const sides = {
  town, available: true, question: SITE, question_label: 'allow it here', questions: [{ slug: SITE, label: 'allow it here', for_label: 'For it', against_label: 'Against it' }],
  sided_by_question: { [SITE]: 3 }, sides_by_question: { [SITE]: { public_for: 1, public_both: 0, public_against: 2, governments: 1 } },
  totals: { meetings_read: 5, public_speakers_for: 7, public_speakers_against: 8, includes_openpublica: false },
}
const none = { questions: [], reason: 'no quotes yet' }
const FULL = `?topic=data-centers&state=AL&city=Testville&town=${ID}`

function draw(search: string, keys: [readonly unknown[], unknown][], node: React.ReactNode = <WhatPeopleSay />) {
  const qc = new QueryClient()
  for (const [k, v] of keys) qc.setQueryData(k, v)
  const html = renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter initialEntries={[`/what-people-say${search}`]}>{node}</MemoryRouter></QueryClientProvider>)
  return { html, keys: qc.getQueryCache().getAll().map((q) => q.queryKey) }
}
const text = (html: string) => html.split(/<[^>]*>/).join('').replace(/\s+/g, ' ')
const STATE: [readonly unknown[], unknown] = [commentMetricsQuery('AL').queryKey, state]
const seeded = (m: object = metrics, topic = 'data-centers', s: object = sides): [readonly unknown[], unknown][] => [
  STATE, [['place', 'by-id', ID], record], [commentMetricsQuery('AL', ID).queryKey, m], [['topic-town-sides', topic, ID], s], [['say-quotes', topic, ID, 12], none],
]

beforeEach(() => get.mockClear())

describe('/what-people-say on a town (#5831)', () => {
  const { html } = draw(FULL, seeded())

  it('names the town and the governments counted, and nothing of the state’s count', () => {
    expect(html).toContain('Data centers · Testville, Alabama')
    expect(text(html)).toContain('10 speakers at 2 meetings of 1 local government in 2026.')
    expect(text(html)).toContain('This page covers Testville, Test County and 2 school districts.')
    expect(text(html)).not.toContain('51 speakers')
  })

  it('shows the count of Home’s card, from the same answer, and is the page that card opens', () => {
    const card = draw('', seeded(), <HomeTalking inFeed townId={ID} />).html
    expect(text(card)).toContain('10 speakers on data centers, at 1 local government serving Testville, Alabama, in 2026')
    expect(card).toContain(`href="/what-people-say${FULL.replace(/&/g, '&amp;')}"`)
  })

  it('asks nothing for the state or the country: every part is the town’s', () => {
    // Read without the state's answer in the cache: a part that asked for it would be there as a request.
    const asked = draw(FULL, seeded().slice(1)).keys
    expect(asked.map((k) => k[0])).toEqual(expect.arrayContaining(['place', 'dc-comment-metrics', 'topic-town-sides', 'say-quotes']))
    for (const k of asked) expect(k, JSON.stringify(k)).toContain(ID)
    expect(text(html)).toContain('From the 5 meetings we’ve read on data centers')
  })

  it('keeps the place list, on the town, with every state in it, and a way to the whole state', () => {
    expect(html).toMatch(/<option value="town" selected="">Testville, Alabama<\/option>/)
    expect(html).toContain('<option value="AL">Alabama</option>')
    expect(html).toMatch(/href="\/what-people-say\?topic=data-centers&amp;state=AL"[^>]*>See all of Alabama</)
  })

  it('keeps the town when another topic is picked, and counts that topic there too', () => {
    expect(html).toContain(`href="/what-people-say?topic=short-term-rentals&amp;state=AL&amp;city=Testville&amp;town=${ID}"`)
    const other = text(draw(FULL.replace('data-centers', 'short-term-rentals'), seeded(metrics, 'short-term-rentals')).html)
    expect(other).toContain('15 speakers who took a side at 3 meetings of 1 local government.')
    expect(other).toContain('This page covers Testville, Test County and 2 school districts.')
  })

  it('says what a city’s list of counties can leave out, behind the info button beside it', () => {
    // The town's note is the last with an info button before the place list; a county's page has nothing to add.
    const note = (h: string) => h.slice(h.indexOf('wps-town-note'), h.indexOf('wps-place'))
    expect(note(html)).toContain('how-calculated-btn')
    const county = { ...town, governments: town.governments.slice(1) }
    expect(note(draw(FULL, seeded({ ...metrics, town: county })).html)).not.toContain('how-calculated-btn')
  })

  it('gives the short list of subjects the whole width: no second column stands empty beside it', () => {
    const row = html.slice(0, html.indexOf('data-testid="wps-concerns"')).split('<div class="').pop()!
    expect(row).toMatch(/^grid items-start gap-4/)
    expect(row).not.toContain('grid-cols')
  })

  it('leaves the sentence out when the place has no government on our record', () => {
    const nobody = { ...town, governments: [] }
    const page = text(draw(FULL, seeded({ ...noComments, town: nobody }, 'data-centers', { ...sides, town: nobody })).html)
    expect(page).not.toContain('This page covers')
    expect(page).toContain('See all of Alabama')
  })

  it('says there are none on record, without the state’s, and leaves the way to the state', () => {
    const empty = text(draw(FULL, seeded(noComments, 'data-centers', { ...sides, sided_by_question: {}, sides_by_question: {}, totals: { ...sides.totals, meetings_read: 0 } })).html)
    expect(empty).toContain('We don’t have any speakers on data centers in Testville, Alabama on record yet.')
    expect(empty).toContain('We don’t have a quote we can show on data centers in Testville, Alabama yet.')
    expect(empty).toContain('See all of Alabama')
    expect(empty).not.toContain('51')
  })

  it('says only that our 2026 recordings have none, when the sides of every year have speakers', () => {
    const page = text(draw(FULL, seeded(noComments)).html)
    expect(page).toContain('We don’t have any speakers on data centers in Testville, Alabama from our own recordings in 2026.')
    expect(page).toContain('From the 5 meetings we’ve read on data centers')
    expect(page).toContain('They are from every year. The line at the top of the page is 2026 only, from the captions of our own recordings, so the two don’t count the same meetings.')
    expect(page).not.toContain('speakers on data centers in Testville, Alabama on record yet')
    // Until the sides are read, or when they can't be, we don't know there are none.
    const waiting = text(draw(FULL, seeded(noComments).filter(([k]) => k[0] !== 'topic-town-sides')).html)
    const unread = text(draw(FULL, seeded(noComments, 'data-centers', { ...sides, available: false, questions: [] })).html)
    for (const p of [waiting, unread]) {
      expect(p).toContain('from our own recordings in 2026.')
      expect(p).not.toContain('on record yet')
    }
  })

  it('finds a town named without its id, as the header’s links name it', () => {
    const [, , ...rest] = seeded()
    const named = draw('?topic=data-centers&state=AL&city=Testville', [STATE, [['place', 'by-name', 'AL', 'Testville'], record], ...rest]).html
    expect(named).toContain('Data centers · Testville, Alabama')
    expect(text(named)).toContain('10 speakers at 2 meetings')
  })

  it('shows no number at all while the town is looked up', () => {
    const wait = text(draw(FULL, [STATE]).html)
    expect(wait).not.toContain('51')
    expect(wait).not.toContain('Data centers ·')
  })
})

describe('what is asked of the API for a town', () => {
  it('is the town alone, never with its state beside it', async () => {
    await commentMetricsQuery('AL', ID).queryFn()
    await fetchDataCenterCommentMeetings({ kind: 'concern', key: 'noise', year: 2026, state: 'AL', townId: ID })
    await fetchTopicQuotes({ topic: 'data-centers', state: 'AL', townId: ID })
    await fetchTopicTownSides('data-centers', ID)
    expect(get.mock.calls.map(([path, o]) => [path, o!.params])).toEqual([
      ['/data-centers/comment-metrics', { year: '2026', town_id: ID }],
      ['/data-centers/comment-meetings', { concern: 'noise', year: '2026', town_id: ID }],
      ['/meeting-quotes', { topic: 'data-centers', town_id: ID }],
      ['/topics/data-centers/town-sides', { town_id: ID }],
    ])
  })
  it('is unchanged for a state and for the country', async () => {
    await commentMetricsQuery('AL').queryFn()
    await commentMetricsQuery(null).queryFn()
    expect(get.mock.calls.map(([, o]) => o!.params)).toEqual([{ year: '2026', state: 'AL' }, { year: '2026' }])
  })
})

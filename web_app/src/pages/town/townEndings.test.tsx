// How a town's pages end (#5248). Names and figures here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { HelpResources } from '../../api/homelessResources'
import type { TopicPlaceMeetings } from '../../api/topics'
import { liveTopicRefs } from '../../utils/townTopicMoments'
import { townMore, townTabs } from '../../utils/townPaths'
import TownLocalHelp, { helpCountText } from './TownLocalHelp'
import TownMore from './TownMore'
import { basisCaption, TopicMomentsBody } from './TownTopicMoments'
import TownTopicsSaid from './TownTopicsSaid'

const id = 'testville_0100001'
const place = { jurisdiction_id: id, name: 'Testville', state_code: 'AL', jurisdiction_type: 'city' }
const at = (tab = '') => `/jurisdiction/${id}${tab}`
const topic = { topicId: '100003', slug: 'short-term-rentals', label: 'Short-term rentals' }
const said = (jurisdiction = id): TopicPlaceMeetings => ({
  topic: '100003', state_code: 'AL', available: true, total: 12, document_total: 0,
  items: ['aaaaaaaaaaa', 'bbbbbbbbbbb'].map((m) => ({
    meeting_id: m, jurisdiction_id: jurisdiction, meeting_date: '2099-12-15', meeting_title: 'City Council',
    url: `/meetings/video/${m}?t=60`, snippet: 'the <mark>short-term rental</mark> rules', youtube_id: m, start_seconds: 60,
  })),
})
const draw = (node: React.ReactNode, seed: [unknown[], unknown][] = [], path = at()) => {
  const client = new QueryClient()
  for (const [k, v] of seed) client.setQueryData(k, v)
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
}
const catalog = [{ topic_id: 100003, name: 'Short-term rentals', query_id: 'short-term-rentals', source: 'curated', status: 'active', meeting_count: 5 }]
const key = ['town', 'topic-moments', '100003', id, 'with-docs']

describe('More for [town]', () => {
  const all = townTabs(id, { events: true, schools: true, publicSafety: true })
  it('leads to three other tabs, news and meetings first, never the page itself', () => {
    expect(townMore(all, at('/government')).map((t) => t.key)).toEqual(['front', 'meetings', 'community'])
    expect(townMore(all, at('/meetings/')).map((t) => t.key)).toEqual(['front', 'community', 'events'])
    expect(townMore(all, at()).map((t) => t.key)).toEqual(['meetings', 'events', 'schools'])
  })
  it('never links to a tab the town does not have', () => {
    expect(townMore(townTabs(id), at()).map((t) => t.key)).toEqual(['meetings', 'money'])
  })
  it('names the town', () => {
    const out = draw(<TownMore place={place} tabs={all} />, [], at('/events'))
    expect(out).toContain('More for Testville')
    expect(out.match(/<li/g)).toHaveLength(3)
  })
})

describe('local help on the front page', () => {
  const list = (total: number, items: unknown[] = []) => ({ available: true, total, items, note: null }) as unknown as HelpResources
  it("shows the Community tab's own total and links to that list", () => {
    const out = draw(<TownLocalHelp place={place} />, [[['homeless-resources', id, 'shelter'], list(12)]])
    expect(out).toContain('12 places on our list')
    expect(out).toContain(`href="${at('/community')}?help=shelter"`)
    expect(out).toContain(`href="${at('/community')}?help=food_pantry"`)
    expect(out).toContain(`href="${at('/community')}?help=health_care"`)
    expect(out).toContain('href="tel:211"')
  })
  it('never prints an address, a withheld one above all', () => {
    const row = { resource_id: 'x', name: 'Sample Haven', address: '1 Private Rd', location_withheld: true }
    const out = draw(<TownLocalHelp place={place} />, [[['homeless-resources', id, 'shelter'], list(1, [row])]])
    expect(out).toContain('1 place on our list')
    expect(out).not.toContain('Private Rd')
  })
  it('says what it does not know instead of a number', () => {
    expect(helpCountText(null, true)).toContain('could not be loaded')
    expect(helpCountText(list(0), false)).toContain('None')
    expect(helpCountText({ ...list(0), available: false }, false)).toContain('not available')
  })
})

describe('said in this town, topic by topic', () => {
  it('shows one passage per topic, with the total and the way to the topic', () => {
    const out = draw(<TownTopicsSaid place={place} />, [[['topics', 'catalog', 'national'], catalog], [key, said()]])
    expect(out).toContain('Said in Testville’s meetings, topic by topic')
    expect(out.match(/<blockquote/g)).toHaveLength(1)
    expect(out).toContain('All 12 meetings')
    expect(out).toContain('/stories/short-term-rentals/alabama?city=Testville')
  })
  it("draws nothing for another government's meetings", () => {
    const out = draw(<TownTopicsSaid place={place} />, [[['topics', 'catalog', 'national'], catalog], [key, said('other_1')]])
    expect(out).not.toContain('blockquote')
    expect(out).not.toContain('topic by topic')
  })
  it('reads data centers by name and the others by id', () => {
    expect(liveTopicRefs([{ id: 'data-centers', title: 'Data centers' }, { id: 'guns', title: 'Firearms' }, { id: 'gone', title: 'Gone' }], { guns: { topicId: 100005 } }))
      .toEqual([{ topicId: 'data-centers', slug: 'data-centers', label: 'Data centers' }, { topicId: '100005', slug: 'guns', label: 'Firearms' }])
  })
  it('gives no example words it does not hold', () => {
    expect(basisCaption('Testville', topic, said().items, 2)).toContain("use the topic's words, newest first")
  })
  it('gives a county no meeting count: its link opens the whole state', () => {
    const county = { ...place, name: 'Sample County', jurisdiction_type: 'county' }
    const out = draw(<TopicMomentsBody data={said()} place={county} topic={topic} />)
    expect(out).toContain('More on this topic')
    expect(out).not.toContain('All 12 meetings')
    expect(out).toContain('href="/stories/short-term-rentals/alabama"')
  })
  it('gives no meeting count when the total includes documents', () => {
    // The documents can be older than every row returned, so the rows alone can't say.
    const out = draw(<TopicMomentsBody data={{ ...said(), document_total: 3 }} place={place} topic={topic} />)
    expect(out).toContain('More on this topic')
    expect(out).not.toContain('12 meetings')
    const rows = said()
    rows.items[0] = { ...rows.items[0]!, kind: 'document', document_type: 'minutes', url: 'https://example.gov/minutes.pdf' }
    const withRow = draw(<TopicMomentsBody data={{ ...rows, document_total: 1 }} place={place} topic={topic} />)
    expect(withRow).toContain('Open the minutes')
    expect(withRow).not.toContain('12 meetings')
    expect(draw(<TopicMomentsBody data={{ ...said(), document_total: undefined }} place={place} topic={topic} />)).not.toContain('12 meetings')
  })
  it('keeps three passages when it stands alone', () => {
    expect(draw(<TopicMomentsBody data={said()} place={place} topic={topic} />).match(/<blockquote/g)).toHaveLength(2)
  })
})

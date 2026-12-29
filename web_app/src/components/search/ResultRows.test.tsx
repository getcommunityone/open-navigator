// Results as plain rows (#5568): each opens our own page, says why it matched, and a town or a topic can be followed.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'

const auth = vi.hoisted(() => ({ isAuthenticated: false, isLoading: false, login: vi.fn() }))
vi.mock('../../contexts/AuthContext', () => ({ useAuth: () => auth }))

import { topicAlertPromise, WEEKLY_EMAIL_SHORT } from '../FollowTargetButton'
import { canFollowPlace, ResultRows, TopicRows, TownRows, type RowResult } from './ResultRows'

const draw = (node: ReactNode) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
const plain = (html: string) => html.split(/<[^>]*>/).join('').replace(/&#x27;/g, "'")

const town: RowResult = {
  title: 'Testville',
  metadata: { jurisdiction_id: 'testville_01', type: 'city', county: 'Sample County', state: 'Alabama', state_code: 'AL', population: 1234 },
}
const topic: RowResult = {
  title: 'Testing topic',
  description: 'Covers <mark>bees</mark> and hives',
  url: '/stories/testing-topic',
  metadata: { topic_slug: 'testing-topic' },
}

describe('a town in the results', () => {
  const html = draw(<TownRows results={[town]} query="testville" />)
  it('opens its page, tells which one it is, and marks the words that matched', () => {
    expect(html).toContain('href="/jurisdiction/testville_01"')
    expect(plain(html)).toContain('City in Sample County, Alabama · 1,234 people')
    expect(html).toMatch(/<mark[^>]*>Testville<\/mark>/)
  })
  it('has a Follow button that says it turns on the weekly email before it is pressed', () => {
    expect(html).toContain('Follow')
    expect(html).toContain(WEEKLY_EMAIL_SHORT)
  })
  it('says a ZIP or a nickname is why it is there', () => {
    const by = (extra: object, query: string) =>
      plain(draw(<TownRows results={[{ ...town, metadata: { ...town.metadata, ...extra } }]} query={query} />))
    expect(by({ zip_code: '00001' }, '00001')).toContain('In ZIP code 00001')
    expect(by({ nickname: 'T-Town' }, 't-town')).toContain('Also called T-Town')
  })
  it('offers Follow only for a place with a government of its own', () => {
    expect(canFollowPlace(town.metadata)).toBe(true)
    expect(canFollowPlace({ jurisdiction_id: 'x', type: 'town', is_government: false })).toBe(false)
    expect(canFollowPlace({ jurisdiction_id: 'x', type: 'special_district' })).toBe(false)
    expect(canFollowPlace({ type: 'city' })).toBe(false)
    // A second row for the town of the same name: the town holds the meetings.
    expect(canFollowPlace({ jurisdiction_id: 'x', type: 'city', is_government: false, stands_in: true })).toBe(false)
  })
  it('marks the whole name when it was typed another way', () => {
    expect(draw(<TownRows results={[{ ...town, title: 'Cañon Test' }]} query="canon test" />)).toMatch(/<mark[^>]*>Cañon Test<\/mark>, AL/)
  })
})

describe('a topic in the results', () => {
  it('opens its story in the state searched, shows what matched, and says Follow turns on alerts', () => {
    const html = draw(<TopicRows results={[topic]} query="bees" stateCode="AL" />)
    expect(html).toContain('href="/stories/testing-topic?state=AL"')
    expect(html).toMatch(/<mark[^>]*>bees<\/mark>/)
    expect(plain(html)).toContain(topicAlertPromise('Testing topic'))
  })
  it('draws a theme of one meeting as a row with no Follow', () => {
    const html = draw(<TopicRows results={[{ title: 'Bees at the park', url: '/meetings/1' }]} query="bees" />)
    expect(html).toContain('href="/meetings/1"')
    expect(html).not.toContain('Follow')
  })
})

describe('the other kinds', () => {
  it('opens a decision’s own page and shows the passage that matched', () => {
    const html = draw(
      <ResultRows
        kind="decisions"
        query="bees"
        results={[{ title: 'Hive permit', url: '/decisions/7', description: 'to keep <mark>bees</mark>', metadata: { jurisdiction: 'Testville', state_code: 'AL', meeting_date: '2026-03-04', outcome: 'Approved' } }]}
      />,
    )
    expect(html).toContain('href="/decisions/7"')
    expect(html).toMatch(/<mark[^>]*>bees<\/mark>/)
    expect(plain(html)).toContain('Testville, AL · Mar 4, 2026 · Approved')
  })
  it('names the body that met when the town is not known, and says the date and outcome once', () => {
    const html = draw(
      <ResultRows
        kind="decisions"
        query="bees"
        results={[{ title: 'Hive permit', url: '/decisions/7', subtitle: 'Land Use • Approved • Testville Council (2026-03-04)', metadata: { jurisdiction: null, meeting_name: 'Testville Council', meeting_date: '2026-03-04', outcome: 'Approved' } }]}
      />,
    )
    expect(plain(html)).toContain('Testville Council · Mar 4, 2026 · Approved')
    expect(plain(html)).not.toContain('2026-03-04')
  })
  it('never makes the title a way out of the site: an outside page is its own link that says so (#4912)', () => {
    const html = draw(<ResultRows kind="news" query="bees" results={[{ title: 'Bees move in', url: 'https://news.example/bees' }]} />)
    expect(html).toMatch(/<a href="https:\/\/news\.example\/bees"[^>]*>View the source<\/a>/)
    expect(html.match(/<a /g)).toHaveLength(1)
  })
})

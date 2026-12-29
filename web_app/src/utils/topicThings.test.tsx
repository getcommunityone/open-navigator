import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import TopicThingCount from '../components/TopicThingCount'
import { TOPIC_THINGS } from './topicThings'

const cameras = { available: true, total: 105, attribution: '', states: [{ state_code: 'AL', state: 'Alabama', cameras: 1 }, { state_code: 'GA', state: 'Georgia', cameras: 100 }] }
const venues = { available: true, states: [{ state_code: 'AL', total: 10, music_venues: 2, arenas_or_stadiums: 1, parks: 7 }, { state_code: 'GA', total: 5, music_venues: 0, arenas_or_stadiums: 1, parks: 4 }] }
const count = (topic: string, data: unknown, state?: string) => TOPIC_THINGS[topic]!.count(data as never, state)

function draw(topic: string, data: unknown, state?: string, stateName: string | null = null) {
  const client = new QueryClient()
  if (data !== undefined) client.setQueryData(TOPIC_THINGS[topic]!.queryKey(state), data)
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <TopicThingCount thing={TOPIC_THINGS[topic]!} stateCode={state} stateName={stateName} blurb="What it is about." />
    </QueryClientProvider>,
  ).split(/<button[\s\S]*?<\/button>/).join('').split(/<[^>]+>/).join(' ').replace(/\s+/g, ' ').trim()
}

describe('one real count per topic tile (#5250)', () => {
  it('counts the country, a state, and none for a state with no row', () => {
    expect(count('license-plate-readers', cameras)).toBe(105)
    expect(count('license-plate-readers', cameras, 'GA')).toBe(100)
    expect(count('license-plate-readers', cameras, 'WY')).toBe(0)
    expect(count('entertainment', venues)).toBe(15)
    expect(count('parks-funding', venues, 'AL')).toBe(7)
  })
  it('leaves out cancelled and dropped data center sites, as the home card does', () => {
    expect(count('data-centers', { counts: { planned: 1, under_construction: 2, operating: 3, status_not_published: 0, cancelled: 50, no_longer_listed: 9 } })).toBe(6)
  })
  it('has no number when the source is not published here', () => {
    expect(count('license-plate-readers', { ...cameras, available: false })).toBeNull()
    expect(draw('license-plate-readers', { ...cameras, available: false })).toBe('What it is about.')
  })
  it('shows no made-up zero when the data center list is missing', () => {
    expect(count('data-centers', { counts: { planned: 0, under_construction: 0, operating: 0, status_not_published: 0 } })).toBeNull()
    expect(count('data-centers', {})).toBeNull()
  })
  it('names the state it covers and agrees in number', () => {
    expect(draw('license-plate-readers', cameras)).toBe('105 license plate cameras DeFlock, a volunteer map')
    expect(draw('license-plate-readers', cameras, 'AL', 'Alabama')).toBe('1 license plate camera in Alabama DeFlock, a volunteer map')
    expect(draw('license-plate-readers', cameras, 'WY', 'Wyoming')).toBe('No license plate cameras on our list in Wyoming DeFlock, a volunteer map')
  })
  it('gives the years a crash count covers', () => {
    const d = { available: true, crashes: 1200, deaths: 1300, first_year: '2020', last_year: '2024', states: [] }
    expect(draw('traffic-safety', d)).toBe('1,200 deadly crashes, 2020 to 2024 Federal crash records (NHTSA)')
  })
  it('says what every count leaves out, and shows no number while it loads', () => {
    for (const t of Object.values(TOPIC_THINGS)) expect(t.how.length).toBeGreaterThan(30)
    expect(draw('license-plate-readers', undefined)).not.toMatch(/\d/)
  })
})

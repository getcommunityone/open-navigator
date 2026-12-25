import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { StreetCrashes } from '../../api/deadlyCrashes'
import { TOPIC_SITES } from '../../topicSites/topicSites'
import { StreetsView, TopicSiteCrashes, crashWhen } from './TopicSiteCrashes'

const text = (html: string) => html.split(/<[^>]+>/).join('')
const bounds = { west: 0, south: 0, east: 0, north: 0 }
const covered = { available: true, first_year: '2020', last_year: '2024', provisional_year: '2024', attribution: 'NHTSA', source_url: 'https://example.gov' }
const STATES = { ...covered, crashes: 5, deaths: 6, states: [{ state_code: 'TX', crashes: 4, deaths: 5, ...bounds }, { state_code: 'AL', crashes: 1, deaths: 1, ...bounds }] }
const STREETS: StreetCrashes = {
  ...covered, state_code: 'AL', city: 'Testville', crashes: 3, deaths: 4, unnamed_crashes: 1,
  roads: [{ road_name: 'Main St', crashes: 2, deaths: 3, items: [{ year: '2024', month: 3, deaths: 2, involved_nonmotorist: true }, { year: '2021', month: null, deaths: 1, involved_nonmotorist: null }] }],
}

function crashes(stateCode: string | null, data: unknown = STATES) {
  const client = new QueryClient()
  client.setQueryData(['deadly-crashes', 'states'], data)
  const out = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/"><TopicSiteCrashes site={TOPIC_SITES['traffic-safety']!} sectionId="safe" stateCode={stateCode} /></StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return text(out)
}
const streets = (road: string | null, d = STREETS) =>
  text(renderToStaticMarkup(<StaticRouter location="/"><StreetsView d={d} road={road} hrefFor={(r) => `?road=${r}`} /></StaticRouter>))

describe('how safe is it?', () => {
  it('counts the place in the label, with the years', () => {
    expect(crashes(null)).toContain('6 people died in 5 deadly crashes in the United States from 2020 to 2024.')
    expect(crashes('AL')).toContain('1 person died in 1 deadly crash in Alabama from 2020 to 2024.')
    expect(crashes('GA')).toContain('The record maps no deadly crash in Georgia')
  })
  it('lists states by name, never by count, and makes no claim about which is safer', () => {
    const out = crashes(null)
    expect(out.indexOf('Alabama')).toBeLessThan(out.indexOf('Texas'))
    expect(out).toContain('They don’t show which state is safer.')
  })
  it('says so when the record isn’t published', () => {
    expect(crashes(null, { ...STATES, available: false, states: [] })).toContain('No data available')
  })
})

describe('one street', () => {
  it('lists the town’s streets, and says how many crashes have no street name', () => {
    const out = streets(null)
    expect(out).toContain('4 people died in 3 deadly crashes in Testville')
    expect(out).toContain('Main St2 deadly crashes')
    expect(out).toContain('1 deadly crash here has no street name')
  })
  it('shows one street’s crashes with the month and year only', () => {
    const out = streets('main st')
    expect(out).toContain('March 2024: 2 people died. Someone outside a moving vehicle')
    expect(out).toContain('2021: 1 person died.')
    expect(crashWhen({ year: '2021', month: 13 })).toBe('2021')
  })
  it('says when a street has none', () => {
    expect(streets('Elm St')).toContain('We have no deadly crash on record for Elm St in Testville.')
  })
})

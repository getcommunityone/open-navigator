// #4022: deadly road crashes on the Traffic safety map.
import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import LayerSwitch from './LayerSwitch'
import CrashLayerFrame, { CRASH_KEY, crashTitle } from './CrashLayerFrame'
import { CRASH_COLOR } from './crashColor'
import { LAYER_WORDS, TRAFFIC_SLUG, ownLayer, parseLayer, resolveLayer } from './mapLayer'
import { buildTopicMapProps, type TopicMapInput } from '../home/topicMapProps'
import { cityWords, deadlyCrashPopupHtml } from '../../lib/deadlyCrashPopup'
import type { CrashStates } from '../../api/deadlyCrashes'

// The frame loads its map in the background. With no browser here, Leaflet fails after the test and turns the run red.
vi.mock('./CrashClusterMap', () => ({ default: () => null }))

const point = { fatal_crash_id: '2024-1', year: '2024', month: 3, deaths: 2, involved_nonmotorist: true, road_name: 'SR-85 <b>', city_name: 'FOREST PARK', county_name: 'Clayton County', state_code: 'GA', lat: 33.6, lon: -84.4 }
const states: CrashStates = { available: true, crashes: 1200, deaths: 1300, first_year: '2020', last_year: '2024', provisional_year: '2024', attribution: 'NHTSA', source_url: 'https://www.nhtsa.gov', states: [{ state_code: 'GA', crashes: 700, deaths: 750, west: -85.6, south: 30.4, east: -80.8, north: 35 }] }

describe('Deadly crashes layer (#4022)', () => {
  it('belongs to Traffic safety, and no other topic gets it', () => {
    expect(parseLayer(new URLSearchParams('layer=crashes'))).toBe('crashes')
    expect(ownLayer('crashes', 'crashes')).toBe('crashes')
    expect(ownLayer('crashes', 'health')).toBeNull()
    expect(ownLayer('crashes', null)).toBeNull()
    const flags = (slug: string) => {
      const p = buildTopicMapProps({ slug, subject: slug, mapState: null, highlight: null, scopeCity: null, byState: [], quotes: [], cardSlot: null, href: () => '/', strongVerbNote: null } as unknown as TopicMapInput)
      return [p.squares.crashLayer, p.shape.crashLayer]
    }
    expect(flags(TRAFFIC_SLUG)).toEqual([true, true])
    expect(flags('entertainment')).toEqual([false, false])
    expect(flags('access-to-health-care')).toEqual([false, false])
  })

  it('Comments stays the default; the crashes show only when asked for', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasCrashes: true }).layer).toBe('comments')
    expect(resolveLayer({ requested: 'crashes', hasSides: true, hasSites: false, hasCrashes: true }).layer).toBe('crashes')
    expect(resolveLayer({ requested: 'crashes', hasSides: true, hasSites: false }).layer).toBe('comments')
  })

  it('the switch offers Deadly crashes beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="crashes" onLayer={() => {}} locations="crashes" />)
    expect(LAYER_WORDS.crashes).toBe('Deadly crashes')
    expect(html).toContain('Deadly crashes')
    expect(html).toContain('Comments')
  })

  it('the popup says where, when and how many died, escaped, and leaves missing values out', () => {
    const h = deadlyCrashPopupHtml(point)
    expect(h).toContain('2 people died')
    expect(h).toContain('SR-85 &lt;b&gt;')
    expect(h).toContain('Forest Park, Clayton County, GA')
    expect(h).toContain('March 2024')
    expect(h).toContain('walking or biking')
    const bare = deadlyCrashPopupHtml({ ...point, deaths: 1, month: null, road_name: null, city_name: null, county_name: null, involved_nonmotorist: null })
    expect(bare).toContain('1 person died')
    expect(bare).not.toContain('walking')
    expect(bare).not.toContain('null')
  })

  it('a city in capitals reads as a name; another spelling is kept', () => {
    expect(cityWords('FOREST PARK')).toBe('Forest Park')
    expect(cityWords('WINSTON-SALEM')).toBe('Winston-Salem')
    expect(cityWords("COEUR D'ALENE")).toBe("Coeur D'Alene")
    expect(cityWords('EAST WINDSOR (HISTORICAL)')).toBe('East Windsor')
    expect(cityWords('McDonough')).toBe('McDonough')
  })

  it('the title counts the served crashes for the scope, and falls back to a plain description without them', () => {
    expect(crashTitle(states, 'GA', 'Georgia').title).toBe('750 people died in road crashes mapped in Georgia from 2020 to 2024')
    expect(crashTitle(states, null, 'United States').title).toBe('1,300 people died in road crashes mapped in the United States from 2020 to 2024')
    expect(crashTitle(states, 'GA', 'Georgia').support).toContain('700 deadly crashes with a location')
    expect(crashTitle(states, 'GA', 'Georgia').support).toContain('The 2024 numbers can still change')
    expect(crashTitle({ ...states, provisional_year: null }, 'GA', 'Georgia').support).not.toContain('still change')
    for (const d of [undefined, { ...states, available: false }, { ...states, states: [] }]) expect(crashTitle(d, 'GA', 'Georgia')).toEqual({ title: 'Deadly crashes · Georgia', support: null })
  })

  it('the frame is keyed with the map colour and credits NHTSA with a link', () => {
    expect(CRASH_KEY.every((k) => k.color === CRASH_COLOR)).toBe(true)
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <CrashLayerFrame scopeLabel="Georgia" stateCode="GA" controls={null} />
      </QueryClientProvider>,
    )
    expect(html).toContain('Deadly crashes · Georgia')
    expect(html).toContain('https://www.nhtsa.gov/research-data/fatality-analysis-reporting-system-fars')
  })
})

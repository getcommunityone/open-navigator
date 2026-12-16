// #3978: music venues and parks on the Entertainment map.
import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import LayerSwitch from './LayerSwitch'
import VenueLayerFrame, { VENUE_COVERAGE_FALLBACK, VENUE_KEY, venueTitle } from './VenueLayerFrame'
import { PARK_COLOR, VENUE_COLOR, venueGroup } from './venueColor'
import { ENTERTAINMENT_SLUG, LAYER_WORDS, TRAFFIC_SLUG, ownLayer, parseLayer, resolveLayer } from './mapLayer'
import { buildTopicMapProps, type TopicMapInput } from '../home/topicMapProps'
import { venuePopupHtml } from '../../lib/venuePopup'
import { STANCE_GREEN } from '../../utils/houseTheme'
import { BOX_COLORS } from '../home/storyColors'

// The frame loads its map in the background. With no browser here, Leaflet fails after the test and turns the run red.
vi.mock('./VenueClusterMap', () => ({ default: () => null }))

// Test-only place: nothing here is served by the app.
const point = {
  entertainment_location_id: 'osm:node/1',
  name: 'Riverside <Amphitheater>',
  location_kind: 'music_venue' as const,
  kind_label: 'Music venue',
  town: 'Testville',
  state_code: 'ZZ',
  source_url: 'https://www.openstreetmap.org/node/1',
  lat: 33.5,
  lon: -86.8,
}

describe('Venues and parks layer (#3978)', () => {
  it('belongs to Entertainment, and no other topic gets it', () => {
    expect(parseLayer(new URLSearchParams('layer=venues'))).toBe('venues')
    expect(ownLayer('venues', 'venues')).toBe('venues')
    expect(ownLayer('venues', 'crashes')).toBeNull()
    expect(ownLayer('venues', null)).toBeNull()
    const flags = (slug: string) => {
      const p = buildTopicMapProps({ slug, subject: slug, mapState: null, highlight: null, scopeCity: null, byState: [], quotes: [], cardSlot: null, href: () => '/', strongVerbNote: null } as unknown as TopicMapInput)
      return [p.squares.venueLayer, p.shape.venueLayer]
    }
    expect(flags(ENTERTAINMENT_SLUG)).toEqual([true, true])
    expect(flags(TRAFFIC_SLUG)).toEqual([false, false])
    expect(flags('data-centers')).toEqual([false, false])
  })

  it('Comments stays the default; the dots show only when asked for', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasVenues: true }).layer).toBe('comments')
    expect(resolveLayer({ requested: 'comments', hasSides: false, hasSites: false, hasVenues: true }).layer).toBe('comments')
    expect(resolveLayer({ requested: 'venues', hasSides: true, hasSites: false, hasVenues: true }).layer).toBe('venues')
    expect(resolveLayer({ requested: 'venues', hasSides: true, hasSites: false }).layer).toBe('comments')
  })

  it('the switch offers Venues and parks beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="venues" onLayer={() => {}} locations="venues" />)
    expect(LAYER_WORDS.venues).toBe('Venues and parks')
    expect(html).toContain('Venues and parks')
    expect(html).toContain('Comments')
  })

  it('music venues and arenas are one mark, parks the other, in colours that are not a side', () => {
    expect(venueGroup('music_venue')).toBe('venue')
    expect(venueGroup('arena_or_stadium')).toBe('venue')
    expect(venueGroup('park')).toBe('park')
    expect(VENUE_COLOR).not.toBe(PARK_COLOR)
    for (const c of [VENUE_COLOR, PARK_COLOR]) {
      expect(c).not.toBe(STANCE_GREEN)
      expect(c).not.toBe(BOX_COLORS.for)
      expect(c).not.toBe(BOX_COLORS.against)
    }
    // The key names each mark in the colour and shape the map draws: round venues, square parks.
    expect(VENUE_KEY.find((k) => k.key === 'venue')).toMatchObject({ color: VENUE_COLOR, shape: 'dot' })
    expect(VENUE_KEY.find((k) => k.key === 'park')).toMatchObject({ color: PARK_COLOR, shape: 'square' })
  })

  it('the card gives name, kind, town and source, escaped, and leaves out what is missing (no meeting count yet)', () => {
    const h = venuePopupHtml(point)
    expect(h).toContain('Riverside &lt;Amphitheater&gt;')
    expect(h).toContain('Music venue')
    expect(h).toContain('Testville, ZZ')
    expect(h).toContain('href="https://www.openstreetmap.org/node/1"')
    expect(h).not.toContain('meeting')
    const bare = venuePopupHtml({ ...point, town: null, state_code: null, source_url: 'javascript:alert(1)' })
    expect(bare).not.toContain('null')
    expect(bare).not.toContain('javascript')
    expect(bare).not.toContain('<a ')
  })

  it('the frame has a plain title, the coverage note behind the info, and the OpenStreetMap credit', () => {
    expect(venueTitle('Georgia')).toBe('Music venues and parks · Georgia')
    const html = renderToStaticMarkup(
      <QueryClientProvider client={new QueryClient()}>
        <VenueLayerFrame scopeLabel="Georgia" stateCode="GA" controls={null} />
      </QueryClientProvider>,
    )
    expect(html).toContain('Music venues and parks · Georgia')
    expect(html).toContain('https://www.openstreetmap.org/copyright')
    expect(html).toContain('© OpenStreetMap contributors')
    expect(html).toContain('data-layer="venues"')
    expect(VENUE_COVERAGE_FALLBACK).toContain('volunteers')
  })
})

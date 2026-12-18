// #4220: USGS fire and EMS and police stations on the Fire and EMS and Police staffing maps.
import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import LayerSwitch from './LayerSwitch'
import { FIRE_EMS_SLUG, LAYER_WORDS, POLICE_SLUG, ownLayer, parseLayer, resolveLayer, stationKindOf } from './mapLayer'
import { POINT_LAYERS, pointLayerOf, pointStateKey, pointMarks } from './pointLayers'
import { PointCredit, PointLine } from './PointLayer'
import { STATION_COLOR } from './stationColor'
import { buildTopicMapProps, type TopicMapInput } from '../home/topicMapProps'
import { stationPopupHtml, usgsDate } from '../../lib/stationPopup'
import type { StationPoint } from '../../api/publicSafetyStations'

vi.mock('../../api/publicSafetyStations', () => ({ fetchStationClusters: vi.fn(), fetchStationStates: vi.fn() }))

const point: StationPoint = { public_safety_station_id: 'usgs:1', name: 'Station <b>4', address: '12 Main St', city: 'Tuscaloosa', state_code: 'AL', zip: '35401', source_updated_on: '2024-03-05', lat: 33.2, lon: -87.5 }

const mapProps = (slug: string) => buildTopicMapProps({ slug, subject: slug, mapState: null, highlight: null, scopeCity: null, byState: [], quotes: [], cardSlot: null, href: () => '/', strongVerbNote: null } as unknown as TopicMapInput)

describe('Stations layer (#4220)', () => {
  it('belongs to the Fire and EMS and Police staffing topics, each with its own kind', () => {
    expect(FIRE_EMS_SLUG).toBe('fire-and-ems')
    expect(POLICE_SLUG).toBe('police-staffing')
    expect(stationKindOf(FIRE_EMS_SLUG)).toBe('fire_ems')
    expect(stationKindOf(POLICE_SLUG)).toBe('police')
    expect(stationKindOf('access-to-health-care')).toBeNull()
    for (const [slug, kind] of [[FIRE_EMS_SLUG, 'fire_ems'], [POLICE_SLUG, 'police']] as const) {
      const p = mapProps(slug)
      expect([p.squares.stationKind, p.shape.stationKind]).toEqual([kind, kind])
    }
    for (const slug of ['access-to-health-care', 'traffic-safety', 'data-centers']) expect(mapProps(slug).squares.stationKind).toBeNull()
  })

  it('is its own layer, and no other topic gets it', () => {
    expect(parseLayer(new URLSearchParams('layer=stations'))).toBe('stations')
    expect(ownLayer('stations', 'stations')).toBe('stations')
    expect(ownLayer('stations', 'health')).toBeNull()
    expect(ownLayer('stations', null)).toBeNull()
    expect(LAYER_WORDS.stations).toBe('Stations')
  })

  it('Comments stays the default; the stations show only when asked for', () => {
    expect(resolveLayer({ requested: null, hasSides: false, hasSites: false, hasStations: true }).layer).toBe('comments')
    expect(resolveLayer({ requested: 'stations', hasSides: true, hasSites: false, hasStations: true }).layer).toBe('stations')
    expect(resolveLayer({ requested: 'stations', hasSides: true, hasSites: false }).layer).toBe('comments')
  })

  it('the layer asks for its own kind of station', () => {
    expect(pointLayerOf('stations', 'fire_ems')).toBe('fire_ems')
    expect(pointLayerOf('stations', 'police')).toBe('police')
    expect(pointLayerOf('stations', null)).toBeNull()
  })

  it('the switch offers Stations beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="stations" onLayer={() => {}} locations="stations" />)
    expect(html).toContain('Stations')
    expect(html).toContain('Comments')
  })

  it('the legend names the colour the map draws with, and only when marks are drawn', () => {
    for (const layer of ['fire_ems', 'police'] as const) {
      const marks = pointMarks(layer, [{ kind: 'station', lat: 0, lon: 0, count: 3, name: null }], (lon, lat) => [lon, lat], 1)
      const key = pointStateKey(layer, marks)
      expect(key.map((k) => k.color)).toEqual([STATION_COLOR])
      expect(POINT_LAYERS[layer].nationalKey.color).toBe(STATION_COLOR)
      expect(pointStateKey(layer, [])).toEqual([])
    }
    expect(STATION_COLOR).toBe('#6D28D9')
  })

  it('the credit names USGS and links to The National Map', () => {
    const html = renderToStaticMarkup(<PointCredit layer="fire_ems" />)
    expect(html).toContain('Stations:')
    expect(html).toContain('href="https://www.usgs.gov/programs/national-geospatial-program/national-map"')
    expect(html).toContain('U.S. Geological Survey, The National Map')
    expect(html).toContain('(public domain)')
  })

  it('the state line says the count, that fire and EMS are not told apart, and that it is not every station', async () => {
    const { fetchStationStates } = await import('../../api/publicSafetyStations')
    vi.mocked(fetchStationStates).mockResolvedValue({ kind: 'fire_ems', available: true, total: 1538, attribution: 'USGS', source_url: 'https://www.usgs.gov', states: [{ state_code: 'AL', stations: 1537, west: -88.5, south: 30.2, east: -84.9, north: 35 }, { state_code: 'GA', stations: 1, west: -85, south: 30, east: -81, north: 35 }] })
    const states = await POINT_LAYERS.fire_ems.states()
    const al = states.line('AL')!
    expect(al.text).toBe('1,537 fire and EMS stations in Alabama.')
    expect(al.basis).toContain('USGS')
    expect(al.basis).toContain('not told apart')
    expect(al.basis).toContain('not every station')
    expect(states.line(null)!.text).toBe('1,538 fire and EMS stations in the United States.')
    expect(states.line('TX')).toBeNull()
    expect(renderToStaticMarkup(<PointLine layer="fire_ems" states={states} stateCode="AL" />)).toContain('1,537 fire and EMS stations in Alabama.')
    vi.mocked(fetchStationStates).mockResolvedValue({ kind: 'police', available: true, total: 1, attribution: 'USGS', source_url: 'u', states: [{ state_code: 'GA', stations: 1, west: 0, south: 0, east: 0, north: 0 }] })
    expect((await POINT_LAYERS.police.states()).line('GA')!.text).toBe('1 police station in Georgia.')
    expect(vi.mocked(fetchStationStates).mock.calls.map((c) => c[0])).toEqual(['fire_ems', 'police'])
  })

  it('each topic asks the API for its own kind of station', async () => {
    const { fetchStationClusters } = await import('../../api/publicSafetyStations')
    vi.mocked(fetchStationClusters).mockResolvedValue({ kind: 'police', available: true, total: 1, zoom: 8, attribution: 'USGS', source_url: 'u', state_code: 'AL', clusters: [], points: [point] })
    const g = await POINT_LAYERS.police.groups('AL', 8)
    expect(vi.mocked(fetchStationClusters).mock.calls[0]![0]).toMatchObject({ kind: 'police', state: 'AL' })
    expect(g.groups).toEqual([{ kind: 'station', lat: 33.2, lon: -87.5, count: 1, name: 'Station <b>4, Tuscaloosa' }])
    await POINT_LAYERS.fire_ems.groups('AL', 8)
    expect(vi.mocked(fetchStationClusters).mock.calls[1]![0]).toMatchObject({ kind: 'fire_ems' })
  })

  it('a station card shows the name, address, USGS date, Directions and the 911 line, and no phone', () => {
    const h = stationPopupHtml(point)
    expect(h).toContain('Station &lt;b&gt;4')
    expect(h).toContain('12 Main St, Tuscaloosa, AL 35401')
    expect(h).toContain('Updated by USGS on March 5, 2024')
    expect(h).toContain('Directions')
    expect(h).toContain('destination=33.2,-87.5')
    expect(h).toContain('In an emergency, call 911.')
    expect(h).not.toContain('tel:')
    expect(h.toLowerCase()).not.toContain('phone')
  })

  it('leaves out what the record does not have', () => {
    const bare = stationPopupHtml({ ...point, address: null, city: null, state_code: null, zip: null, source_updated_on: null })
    expect(bare).not.toContain('Updated by USGS')
    expect(bare).not.toContain('null')
    expect(bare).toContain('In an emergency, call 911.')
    expect(usgsDate(null)).toBeNull()
    expect(usgsDate('2024-12-31T00:00:00Z')).toBe('December 31, 2024')
  })
})

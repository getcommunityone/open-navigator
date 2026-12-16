// #4023: clustered locations maps draw shaded state and county shapes until street level.
import { readFileSync } from 'node:fs'
import { describe, expect, it, vi } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import CameraLayerFrame from './CameraLayerFrame'
import HealthLayerFrame from './HealthLayerFrame'
import { areaKey } from './areaKey'
import { STREET_MAP_ZOOM, isStreetMap, stateShapes } from './clusterMapMath'
import { LOCATIONS_COUNTY_FILL } from '../home/locationsLayer'
import { HOUSE_THEME } from '../../utils/houseTheme'

// The frame loads its map in the background. With no browser here, Leaflet fails after the test and turns the run red.
vi.mock('./HealthClusterMap', () => ({ default: () => null }))
vi.mock('./CameraClusterMap', () => ({ default: () => null }))

describe('shaded shapes until street level (#4023)', () => {
  it('the road map starts at street level, never at a state or county view', () => {
    expect(STREET_MAP_ZOOM).toBe(12)
    expect([3, 7, 9, 11.75].map(isStreetMap)).toEqual([false, false, false, false])
    expect([12, 14, 18].map(isStreetMap)).toEqual([true, true, true])
  })

  it('picks a state and its counties by FIPS, with or without the leading zero', () => {
    const shapes = [{ id: '01' }, { id: '13' }, { id: '01001' }, { id: 1003 }, { id: '13001' }, {}]
    expect(stateShapes(shapes, 'AL')).toEqual([{ id: '01' }, { id: '01001' }, { id: 1003 }])
    expect(stateShapes(shapes, 'GA')).toEqual([{ id: '13' }, { id: '13001' }])
    expect(stateShapes(shapes, 'GU')).toEqual([]) // no shapes: the map falls back to the road map
  })

  it('the key names the fill the map draws: states nationally, counties in a state', () => {
    expect(areaKey(null)).toMatchObject({ label: 'State', color: HOUSE_THEME.neutral })
    expect(areaKey('AL')).toMatchObject({ label: 'County', color: LOCATIONS_COUNTY_FILL })
    for (const Frame of [HealthLayerFrame, CameraLayerFrame]) {
      expect(renderToStaticMarkup(<Frame stateCode="AL" scopeLabel="Alabama" controls={null} />)).toContain('County')
      expect(renderToStaticMarkup(<Frame scopeLabel="United States" controls={null} />)).toContain('>State<')
    }
  })

  it('both clustered maps use the shared base, not a road map of their own', () => {
    for (const f of ['HealthClusterMap', 'CameraClusterMap']) {
      const src = readFileSync(new URL(`./${f}.tsx`, import.meta.url), 'utf8')
      expect(src).toContain('<AreaBasemap')
      expect(src).not.toContain('TileLayer')
    }
  })
})

import { existsSync, readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { describe, expect, it } from 'vitest'
import { CENSUS_MAP_UI_HELP } from '../utils/censusDataDictionary'

const read = (path: string) => readFileSync(fileURLToPath(new URL(path, import.meta.url)), 'utf8')
const page = read('./CensusDrilldownMapPage.tsx')

/** The words a reader sees: text between tags, and strings, with the code's own comments left out. */
const withoutComments = page.replace(/\/\*[\s\S]*?\*\//g, '').replace(/(^|\s)\/\/[^\n]*/g, '$1')

describe('the Maps page (#5538)', () => {
  it('works out every rank with the function that orders the list', () => {
    for (const [ranks, values] of [
      ['stateRankById', 'stateDisplayById'],
      ['countyRankByGeoid', 'countyDisplayByGeoid'],
      ['placeRankByGeoid', 'placeDisplayByGeoid'],
      ['zctaRankByZcta', 'zctaDisplayByZcta'],
    ])
      expect(page).toContain(`const ${ranks} = useMemo(() => ranksOf(${values}, censusMetricRankDirection(metricSlug))`)
    expect(page).not.toMatch(/direction === 'lower' \? a/)
  })

  it('gives the map one title, one key and one bar', () => {
    expect(page).toContain('title={mapTitle}')
    expect(page).toContain('legend={mapKey}')
    expect(page.match(/<ChoroplethLegend/g)).toHaveLength(1)
    expect(page.match(/<MapStatusBar/g)).toHaveLength(1)
  })

  it('has no strip of icon buttons that only a wide screen shows', () => {
    expect(page).not.toContain('CensusMapLeftRail')
    expect(existsSync(fileURLToPath(new URL('../components/CensusMapLeftRail.tsx', import.meta.url)))).toBe(false)
    expect(page.match(/<MapPickers/g)).toHaveLength(1)
  })

  it('never tells a reader to run a script or look for a file', () => {
    const jargon = /\b(npm run|python |export_census|prep_zcta|sidecar|GeoJSON|TopoJSON|vintage list)\b/i
    for (const [name, words] of Object.entries(CENSUS_MAP_UI_HELP)) expect(`${name}: ${words}`).not.toMatch(jargon)
    const shown = [...withoutComments.matchAll(/>\s*([A-Z][^<>{}=;]{15,})\s*</g)].map((m) => m[1]!)
    expect(shown.length).toBeGreaterThan(3)
    for (const words of shown) expect(words).not.toMatch(jargon)
  })
})

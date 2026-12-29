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
      // A county's towns and ZIP codes are ranked among themselves, as the list beside the map lists them.
      ['placeRankByGeoid', 'onlyIn(placeDisplayByGeoid, placeIdsInCounty)'],
      ['zctaRankByZcta', 'onlyIn(zctaDisplayByZcta, zctaIdsInCounty)'],
    ])
      expect(page).toContain(`const ${ranks} = useMemo(() => ranksOf(${values}, censusMetricRankDirection(metricSlug))`)
    expect(page).not.toMatch(/direction === 'lower' \? a/)
  })

  it('names the year the figures are from, not the year picked, wherever it shows them', () => {
    expect(page).toMatch(/const placeYear = nearestYear\(placeYears, displayVintage\)/)
    expect(page).toContain('year: figureYear,')
    expect(page).toContain('estimates ending in ${figureYear}.')
    expect(page).toContain('barLabel={`${measureWords(metricLabel, valueMode)}, ${figureYear}`}')
    expect(page).toContain('{measureWords(metricLabel, valueMode)}, {cardYear}')
  })

  it('leaves a picked town or ZIP code behind with the view it was picked in', () => {
    expect(page).toContain("const pinnedZcta = view === 'zip' ? zctaPin : null")
    expect(page).toContain("const pinnedPlace = view === 'place' ? placePin : null")
    expect(page).toContain('value: liveValue ?? null,')
  })

  it('takes inflation off with the year a figure is from', () => {
    expect(page).not.toMatch(/deflate\([^)]*displayVintage/)
    expect(page.match(/deflate\(rawCurrent, cardYear,/g)).toHaveLength(2)
  })

  it('speaks of planning regions for Connecticut only', () => {
    expect(page).toMatch(/const regionsOnly = selectedStateFips === '09' && \(view === 'state' \|\| view === 'county'\) && Object\.keys\(countyFeatureById\)\.length > 0/)
  })

  it('puts ZIP code figures through the same three kinds of number as every other place', () => {
    expect(page).toContain('out[zcta] = displayValueForMode(valueMode,')
  })

  it('never compares a count with an average of the states, nor calls that average the U.S. figure', () => {
    expect(page).toContain("(askedMode === 'vs_natl' && isCount) ? 'raw' : askedMode")
    expect(page).toContain("noCompare={isCount ? 'not available for counts, such as population.' : null}")
    for (const file of ['../components/explorer/MapPickers.tsx', '../utils/rankedPlaces.ts', '../components/CensusMapLegends.tsx']) expect(read(file)).not.toMatch(/compared with the U\.S\.|the U\.S\. figure/i)
  })

  it('says outlines are missing only when we hold none, not while they load or after a failed request', () => {
    expect(page.match(/we don't have \$\{of\} outlines/g)).toHaveLength(1)
    expect(page).toContain("outlinesMissing('ZIP code', zctaTopo, zctaTopoFailed)")
    expect(page).toContain("outlinesMissing('city and town', placesGeoJson, placesFailed)")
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

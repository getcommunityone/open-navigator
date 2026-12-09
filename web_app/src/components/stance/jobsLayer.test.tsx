// #2709: American Job Centers on the Jobs and workforce map.
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SiteCard from './SiteCard'
import SiteCreditLine from './SiteCreditLine'
import LayerSwitch from './LayerSwitch'
import { JOBS_SLUG, LAYER_WORDS, layerNote, ownLayer, resolveLayer, topicSites } from './mapLayer'
import { clusterTitle, drawableSites, siteKey, stateBubbleTitle, toJobSite } from './siteMarkers'

const base = { resource_id: 'ajc:1', name: 'Tuscaloosa Career Center', resource_type: 'american_job_center_comprehensive', latitude: 33.2, longitude: -87.5, state_code: 'AL', city: 'Tuscaloosa', address: '1 Main St, Tuscaloosa, AL 35401', phone: '205-555-0100', website_url: 'https://jobs.example' }

describe('Job centers layer (#2709)', () => {
  const census = toJobSite({ ...base, geocode_source: 'census_batch' })
  const osm = toJobSite({ ...base, resource_id: 'ajc:2', geocode_source: 'nominatim' })

  it('is the Jobs and workforce topic own layer, drawn as the locations layer', () => {
    expect(topicSites(JOBS_SLUG, [1])).toEqual([1])
    expect(topicSites('data-centers', [1])).toEqual([1])
    expect(topicSites('housing', [1])).toBeNull()
    expect(ownLayer('jobs', 'jobs')).toBe('jobs')
    expect(ownLayer('jobs', 'shelters')).toBeNull()
    expect(ownLayer('jobs', null)).toBeNull()
    expect(resolveLayer({ requested: 'jobs', hasSides: true, hasSites: true })).toEqual({ layer: 'sites', fellBack: false })
    expect(layerNote(resolveLayer({ requested: 'jobs', hasSides: true, hasSites: false }), 'Idaho', null, 'jobs')).toBe('No job center locations are mapped in Idaho yet, so the map shows meetings by county.')
    expect(LAYER_WORDS.jobs).toBe('Job centers')
  })

  it('draws a center as one kind of mark, keyed and counted', () => {
    expect(drawableSites([census, osm])).toHaveLength(2)
    expect(siteKey([census, osm]).map((i) => i.label)).toEqual(['American Job Center (2)'])
    expect(clusterTitle({ counts: { operating: 0, under_construction: 0, planned: 0, job_center: 3 } })).toBe('3 job centers close together')
    expect(stateBubbleTitle('Alabama', { n: 1, counts: { operating: 0, under_construction: 0, planned: 0, job_center: 1 } })).toBe('Alabama: 1 job center')
  })

  it('the card shows name, type, address, phone and website', () => {
    const h = renderToStaticMarkup(<SiteCard sites={[census]} />)
    expect(h).toContain('Tuscaloosa Career Center')
    expect(h).toContain('Comprehensive American Job Center')
    expect(h).toContain('1 Main St, Tuscaloosa, AL 35401')
    expect(h).toContain('tel:2055550100')
    expect(h).toContain('https://jobs.example')
    expect(h).not.toContain('OpenStreetMap')
  })

  it('credits OpenStreetMap only for a center it placed, with a link to its copyright page', () => {
    expect(renderToStaticMarkup(<SiteCard sites={[osm]} />)).toContain('https://www.openstreetmap.org/copyright')
    expect(renderToStaticMarkup(<SiteCreditLine sites={[census]} />)).not.toContain('OpenStreetMap')
    const line = renderToStaticMarkup(<SiteCreditLine sites={[census, osm]} />)
    expect(line).toContain('CareerOneStop')
    expect(line).toContain('Geocoding © OpenStreetMap contributors')
  })

  it('the switch offers Job centers beside Comments', () => {
    const html = renderToStaticMarkup(<LayerSwitch layer="sites" onLayer={() => {}} locations="jobs" />)
    expect(html).toContain('Job centers')
    expect(html).toContain('Comments')
  })
})

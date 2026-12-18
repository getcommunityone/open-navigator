import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { districtLines, type LegislativeDistricts } from '../../lib/legislativeDistricts'
import { LegislativeDistrictAnswer } from './LegislativeDistrictFinder'

// Test-only stand-in answer (made-up names and GEOIDs): nothing here is served.
const answer: LegislativeDistricts = {
  state_senate: {
    layer: 'sldu',
    geoid: '99021',
    legislative_district_id: 'sldu:99021',
    district_label: 'State Senate District 21',
    members: [{ name: 'Test Senator', person_id: 'p-1', role_title: 'Senator' }],
  },
  state_house: {
    layer: 'sldl',
    geoid: '99063',
    legislative_district_id: 'sldl:99063',
    district_label: 'State House District Test 08',
    members: [
      { name: 'Rep One', person_id: null, role_title: 'Representative' },
      { name: 'Rep Two', person_id: null, role_title: 'Representative' },
      { name: 'Rep Three', person_id: null, role_title: 'Representative' },
    ],
  },
  us_house: { layer: 'cd', geoid: '9907', legislative_district_id: 'cd:9907', district_label: 'Congressional District 7', members: [] },
  source: 'U.S. Census Bureau Geocoder (current boundaries)',
}

const html = (data: LegislativeDistricts) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <LegislativeDistrictAnswer data={data} />
    </MemoryRouter>,
  )

describe('state and U.S. House district answer (#4404)', () => {
  it('lists the chambers in order and leaves out one the point has none of', () => {
    expect(districtLines(answer).map((l) => l.chamber)).toEqual(['State senate', 'State house', 'U.S. House'])
    expect(districtLines({ ...answer, state_house: null }).map((l) => l.chamber)).toEqual(['State senate', 'U.S. House'])
  })

  it('names each member, links one we have a page for, and joins several seats in plain words', () => {
    const h = html(answer)
    expect(h).toContain('State senate: <strong>State Senate District 21</strong>')
    expect(h).toContain('href="/person/p-1"')
    expect(h.replace(/<[^>]+>/g, '')).toContain('Held by Rep One, Rep Two and Rep Three.')
  })

  it('says we don’t hold the seat rather than guess', () => {
    expect(html(answer).replace(/<[^>]+>/g, '')).toContain('U.S. House: Congressional District 7. We don’t have who holds this seat yet.')
  })

  it('says so when the point is in no state’s districts', () => {
    expect(html({ state_senate: null, state_house: null, us_house: null, source: 'x' })).toContain('isn’t in a U.S. state’s districts')
  })
})

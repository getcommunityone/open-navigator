import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { CouncilDistrict } from '../../lib/councilDistricts'
import { DistrictAnswer } from './CouncilDistrictFinder'

const base: CouncilDistrict = {
  council_district_id: 'tuscaloosa_0177256:3',
  district_number: 3,
  district_label: 'District 3',
  is_vacant: false,
  member_name: 'Richard Henry',
  person_id: 'p-henry',
  contact_email: 'rhenry@city.example.gov',
  contact_phone: '(205) 861-8644',
  district_url: 'https://city.example.gov/district-3',
  polling_place: 'City Hall, 1 Main Street',
  polling_note: 'Next Election: March 2029',
  label_lat: 33.25,
  label_lon: -87.55,
  geometry: { type: 'Polygon', coordinates: [] },
}
const html = (district: CouncilDistrict | null) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <DistrictAnswer district={district} placeName="Tuscaloosa" />
    </MemoryRouter>,
  )

describe('district answer (#4218)', () => {
  it('names the district and its member, with call, email, the city page and where to vote', () => {
    const h = html(base)
    expect(h).toContain('You’re in <strong>District 3</strong>')
    expect(h).toContain('href="/person/p-henry"')
    expect(h).toContain('Richard Henry')
    expect(h).toContain('href="tel:2058618644"')
    expect(h).toContain('href="mailto:rhenry@city.example.gov"')
    expect(h).toContain('href="https://city.example.gov/district-3"')
    expect(h).toContain('vote at City Hall, 1 Main Street')
    expect(h).toContain('Next Election: March 2029')
  })

  it('says a vacant seat is vacant and names no one, with the contact the city lists', () => {
    const h = html({ ...base, is_vacant: true, member_name: null, person_id: null, contact_email: 'mayor@city.example.gov' })
    expect(h).toContain('The seat is vacant right now.')
    expect(h).not.toContain('Your council member')
    expect(h).toContain('The city lists this contact for the district')
  })

  it('says when the spot is outside every district', () => {
    expect(html(null)).toContain('outside Tuscaloosa’s council districts')
  })
})

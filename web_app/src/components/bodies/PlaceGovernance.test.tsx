import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { GoverningNote } from './PlaceGovernance'
import { governedBy, type JurisdictionBodies } from '../../lib/governingBodies'

const community: JurisdictionBodies = {
  jurisdiction_id: 'arlington_5103000', jurisdiction_name: 'Arlington', state_code: 'VA', state: 'Virginia',
  governing_jurisdiction_id: 'arlington_county_51013', governing_basis: 'county', governing_name: 'Arlington County', bodies: [],
}
const county: JurisdictionBodies = {
  jurisdiction_id: 'arlington_county_51013', jurisdiction_name: 'Arlington County', state_code: 'VA', state: 'Virginia',
  governing_jurisdiction_id: null, governing_basis: null, governing_name: null, bodies: [],
}

describe('community pages say who governs them (#2762)', () => {
  it('says the community is part of its county, in plain words, with a link to its page', () => {
    const html = renderToStaticMarkup(<MemoryRouter><GoverningNote data={community} /></MemoryRouter>)
    expect(html).toContain('Arlington is part of ')
    expect(html).toContain('href="/jurisdiction/arlington_county_51013/meetings"')
    expect(html).toContain('Arlington County</a>.')
  })

  it('keeps the Census reason behind the ⓘ, not in the headline', () => {
    const g = governedBy(community)!
    expect(g.headline).toBe('Arlington is part of Arlington County.')
    expect(g.headline).not.toContain('Census')
    expect(g.how).toContain('community with no government of its own')
  })

  it('says nothing for a government', () => {
    expect(governedBy(county)).toBeNull()
    expect(renderToStaticMarkup(<MemoryRouter><GoverningNote data={county} /></MemoryRouter>)).toBe('')
  })

  it('names a merged city-county plainly', () => {
    const g = governedBy({ ...community, jurisdiction_name: 'Davidson County', governing_basis: 'consolidated_city', governing_name: 'Nashville (Metro Nashville and Davidson County)' })!
    expect(g.headline).toBe('Davidson County is governed by Nashville (Metro Nashville and Davidson County).')
  })

  it('a town or township reads as such behind the ⓘ', () => {
    expect(governedBy({ ...community, governing_basis: 'town_or_township', governing_name: 'Hempstead' })!.how).toContain('the town or township')
  })

  it('says a county with no government is governed by the city with the same area (#2763)', () => {
    const g = governedBy({ ...community, jurisdiction_name: 'Manassas', governing_basis: 'same_area_city', governing_name: 'Manassas city' })!
    expect(g.headline).toBe('Manassas is governed by Manassas city.')
    expect(g.how).toContain('same area')
    expect(g.how).not.toContain('the county that holds')
  })

  it('says nothing for a county governed by its towns and the state (basis none, no target)', () => {
    expect(governedBy({ ...community, jurisdiction_name: 'Franklin County', governing_jurisdiction_id: null, governing_basis: 'none', governing_name: null })).toBeNull()
  })
})

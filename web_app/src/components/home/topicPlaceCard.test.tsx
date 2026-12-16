import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import SiteCard from '../stance/SiteCard'
import { topicPlaceCard } from '../stance/mapLayer'
import { toShelterSite, type MapSite } from '../stance/siteMarkers'

/**
 * The home left column under a drilled state (#3979): "So far" and "What happens next", then a place card
 * only when that place belongs to the topic. The map stays mounted when the topic changes, so the column
 * is given the card that was already open.
 */
function leftColumn(slug: string, open: readonly MapSite[] | null) {
  const shown = topicPlaceCard(slug, open)
  return renderToStaticMarkup(
    <div data-left-column="">
      <h2>So far · Georgia</h2>
      <h2>What happens next · Georgia</h2>
      {shown ? <SiteCard sites={shown} /> : null}
    </div>,
  )
}

const shelter = toShelterSite({
  id: 'wd',
  name: 'William Davies Homeless Shelter Inc.',
  latitude: 33.75,
  longitude: -84.39,
  state_code: 'GA',
})

describe('the home left column on a topic (#3979)', () => {
  it('a fresh Entertainment load shows So far and What happens next, and no shelter card', () => {
    const html = leftColumn('entertainment', null)
    expect(html).toContain('So far · Georgia')
    expect(html).toContain('What happens next · Georgia')
    expect(html).not.toContain('data-site-card')
    expect(html).not.toContain('William Davies Homeless Shelter Inc.')
  })

  it('switching from Homelessness and shelters to Entertainment leaves the open shelter card behind', () => {
    const before = leftColumn('homelessness-and-shelters', [shelter])
    expect(before).toContain('data-site-card')
    expect(before).toContain('William Davies Homeless Shelter Inc.')
    const after = leftColumn('entertainment', [shelter])
    expect(after).toContain('So far · Georgia')
    expect(after).toContain('What happens next · Georgia')
    expect(after).not.toContain('data-site-card')
    expect(after).not.toContain('William Davies Homeless Shelter Inc.')
  })
})

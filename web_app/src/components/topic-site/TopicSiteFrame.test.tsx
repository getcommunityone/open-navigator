import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { StaticRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import { TOPIC_SITES } from '../../topicSites/topicSites'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { ALL_SCREENS, ActiveScreenContext, createActiveScreenStore, useScreenActive } from '../stance/ActiveScreen'
import TopicSiteFrame from './TopicSiteFrame'
import { TopicSiteTown, TopicSiteWhoDecides } from './TopicSiteTown'

vi.mock('../../contexts/LocationContext', () => ({ useLocation: () => ({ location: null }), useSavedLocation: () => null }))

const site = TOPIC_SITES['data-centers']!
const TOWN = { stateCode: 'AL', city: 'Tuscaloosa' }

function html(node: ReactNode, client = new QueryClient()) {
  const out = renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <StaticRouter location="/stories/data-centers">{node}</StaticRouter>
    </QueryClientProvider>,
  )
  client.clear()
  return out
}
const frame = (sectionId: string | null, place: { stateCode?: string; city?: string }, town: typeof TOWN | null, label: string) =>
  html(
    <TopicSiteFrame
      active={{ site, section: site.sections.find((s) => s.id === sectionId) ?? null }}
      place={place}
      town={town}
      scopeLabel={label}
      headline="A finding"
      share={{ title: 't' }}
      placeOpen={false}
      onPlaceOpenChange={() => {}}
      onApply={() => {}}
    >
      <p>content</p>
    </TopicSiteFrame>,
  )

describe('a topic site page (#5254)', () => {
  it('has a way back, marks its own page, names its place, and carries the neutral line', () => {
    const out = frame('map', TOWN, TOWN, 'Alabama')
    expect(out).toMatch(/aria-current="page"[^>]*>Map</)
    expect(out.match(/aria-current="page"/g)!.length).toBeLessThanOrEqual(2) // the menu's, and the breadcrumb's
    expect(out).toContain('href="/stories/data-centers/alabama?city=Tuscaloosa&amp;section=sites"')
    expect(out).toContain('Alabama')
    expect(out).toContain(NEUTRAL_LINE)
    expect(out).toContain('screen=overview') // the story, with everything no page shows
  })
  it('names the reader’s town in the menu and opens the page on it, even from the national page', () => {
    const out = frame(null, {}, TOWN, 'National')
    expect(out).toMatch(/href="\/stories\/data-centers\/alabama\?city=Tuscaloosa&amp;section=town"[^>]*>Tuscaloosa</)
    expect(out).toMatch(/href="\/stories\/data-centers\?section=map"[^>]*>Map</)
  })
  it('says "Your town" when we don’t know it', () => {
    expect(frame(null, {}, null, 'National')).toContain('>Your town<')
  })
  it('links town-only menu sections to the saved town when the address has no city', () => {
    const lpr = TOPIC_SITES['license-plate-readers']!
    const out = html(
      <TopicSiteFrame
        active={{ site: lpr, section: null }}
        place={{}}
        town={TOWN}
        scopeLabel="National"
        headline="A finding"
        share={{ title: 't' }}
        placeOpen={false}
        onPlaceOpenChange={() => {}}
        onApply={() => {}}
      >
        <p>content</p>
      </TopicSiteFrame>,
    )
    expect(out).toMatch(/href="\/stories\/license-plate-readers\/alabama\?city=Tuscaloosa&amp;section=town"[^>]*>Tuscaloosa</)
    expect(out).toMatch(/href="\/stories\/license-plate-readers\/alabama\?city=Tuscaloosa&amp;section=ask"[^>]*>Ask your town</)
    expect(out).toMatch(/href="\/stories\/license-plate-readers\/alabama\?city=Tuscaloosa&amp;section=file"[^>]*>One town’s file</)
  })
})

describe('the town pages', () => {
  it('ask for a town when none is chosen', () => {
    const none = { site, stateCode: null, city: null, onAskPlace: () => {} }
    expect(html(<TopicSiteTown {...none} />)).toContain('Choose your town')
    expect(html(<TopicSiteWhoDecides {...none} />)).toContain('/who-governs')
  })
  it('say plainly when we hold no meeting of the town’s own on the topic', () => {
    const client = new QueryClient()
    client.setQueryData(['topic-site', 'place', 'AL', 'Tuscaloosa'], { jurisdiction_id: 'j1', name: 'Tuscaloosa', state_code: 'AL' })
    client.setQueryData(['town', 'topic-moments', '100001', 'j1', 'with-docs'], { available: true, items: [], meetings: [], places: [] })
    const out = html(<TopicSiteTown site={site} stateCode="AL" city="Tuscaloosa" onAskPlace={() => {}} />, client)
    expect(out).toContain('We hold no meeting of Tuscaloosa’s own government where data centers came up.')
  })
})

it('every screen on a site page is in view at once', () => {
  const store = createActiveScreenStore()
  store.set(ALL_SCREENS)
  const Probe = ({ id }: { id: string }) => <i>{String(useScreenActive(id, false))}</i>
  const out = html(<ActiveScreenContext.Provider value={store}><Probe id="sites" /><Probe id="jobs" /></ActiveScreenContext.Provider>)
  expect(out).toBe('<i>true</i><i>true</i>')
})

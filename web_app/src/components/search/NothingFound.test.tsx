import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('../../contexts/LocationContext', () => ({ useSavedLocation: () => null }))

import NothingFound from './NothingFound'
import TownsNamed from './TownsNamed'
import { SCHOOLS_OFFERED } from '../../utils/schoolLookup'

const noop = () => {}
const TOPIC = { topic_id: 1, name: 'Testing topic', query_id: 'testing-topic' }
const TOWN = { label: 'Beesville, AL', icon: 'town', url: '/jurisdiction/beesville_01' }
const html = (p: Partial<Parameters<typeof NothingFound>[0]>) => {
  const qc = new QueryClient()
  qc.setQueryData(['search-topics-offered'], [TOPIC])
  qc.setQueryData(['search-towns', 'bees'], [TOWN])
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <NothingFound q="bees" state="" city="" chips={[]} onWholeState={noop} onNationwide={noop} onClearAll={noop} {...p} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('Nothing found (#4267)', () => {
  it('in a town: offers the state, the country, and the town’s own page', () => {
    const out = html({ state: 'AL', city: 'Tuscaloosa' })
    expect(out).toContain('Nothing found for “bees” in Tuscaloosa, AL')
    expect(out).toContain('Search all of Alabama')
    expect(out).toContain('Search the whole country for “bees”')
    expect(out).toContain('href="/your-town?state=AL&amp;city=Tuscaloosa"')
  })

  it('names each filter it can take off', () => {
    const out = html({ chips: [{ key: 'cause_id', label: 'Cause: Housing', remove: noop }] })
    expect(out).toContain('Remove Cause: Housing')
    expect(out).not.toContain('Clear all filters')
    expect(out).not.toContain('Search the whole country')
  })

  it('talks about words only when there are some', () => {
    expect(html({})).toContain('Try fewer or different words.')
    expect(html({ q: '', chips: [{ key: 'ein', label: 'EIN', remove: noop }] })).toContain('Try taking a filter off.')
  })

  it('leads on to the topics, to towns by that name and to choosing a town (#5568)', () => {
    const next = html({ state: 'AL' }).split('data-testid="search-empty-next"')[1]
    expect(next).toContain('Search the whole country for “bees”')
    expect(next).toContain('href="/stories/testing-topic?state=AL"')
    expect(next).toContain('href="/jurisdiction/beesville_01"')
    expect(next).toMatch(/<button[^>]*>Choose a town<\/button>/)
  })

  it('nationwide with no filter: still leads somewhere, and offers no wider search', () => {
    const out = html({})
    expect(out).not.toContain('Search the whole country')
    expect(out).toContain('href="/browse-topics"')
    expect(out).toContain('href="/chat"')
  })

  it('quoted zero-result search: states how many transcripts were searched (#4366)', () => {
    const out = html({ q: '"Metopio"', meetingsSearched: 365421 })
    expect(out).toContain('No mentions found in 365,421 meeting transcripts we searched.')
    expect(html({ q: 'Metopio', meetingsSearched: 365421 })).not.toContain('transcripts we searched')
    expect(html({ q: '"Metopio"', meetingsSearched: 0 })).not.toContain('transcripts we searched')
  })
})

describe('under a card for what the words name (#5832)', () => {
  const draw = (q: string, state: string, schools: object[], towns: object[] = []) => {
    const qc = new QueryClient()
    qc.setQueryData(['search-schools', `${q}|${state}`, state, '', SCHOOLS_OFFERED], { available: true, state_code: state || null, total: schools.length, items: schools })
    qc.setQueryData(['search-towns', q], towns)
    return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><NothingFound q={q} state={state} city="" chips={[]} onWholeState={noop} onNationwide={noop} onClearAll={noop} /></MemoryRouter></QueryClientProvider>)
  }
  it('says that nothing else was found when a school was', () => {
    expect(draw('bees elementary', '', [{ ncessch: '1' }])).toContain('Nothing else found for “bees elementary”')
    expect(draw('bees elementary', 'AL', [{ ncessch: '1' }])).toContain('Nothing else found for “bees elementary” in Alabama')
    expect(draw('bees elementary', '', [])).toContain('Nothing found for “bees elementary”')
  })
  it('says so for a town with that name, and not for one that only starts with it', () => {
    const town = { ...TOWN, label: 'Bees, GA' }
    expect(draw('bees', 'GA', [], [town])).toContain('Nothing else found for “bees” in Georgia')
    expect(draw('bees', 'GA', [], [TOWN])).toContain('Nothing found for “bees” in Georgia')
  })
})

describe('towns with the very name searched for (#5806)', () => {
  const town = { label: 'Bees, GA', detail: 'City in Georgia', icon: 'town', url: '/jurisdiction/bees_13' }
  const community = { label: 'Bees, AL', detail: 'Community in Sample County, Alabama', icon: 'town', url: '/jurisdiction/sample_01', kind: 'Community' }
  const draw = (q: string, state = 'GA', found: object[] = [town, TOWN]) => {
    const qc = new QueryClient()
    qc.setQueryData(['search-towns', q], found)
    return renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><TownsNamed q={q} state={state} /></MemoryRouter></QueryClientProvider>)
  }
  it('are offered over the results, and towns that only start with it are not', () => {
    expect(draw('bees')).toContain('href="/jurisdiction/bees_13"')
    expect(draw('bees')).not.toContain('Beesville')
    expect(draw('bee')).toBe('')
  })
  it('say whose page a community opens, with the reader’s own state first (#5825)', () => {
    const out = draw('bees', 'AL', [town, community])
    expect(out).toContain('Community in Sample County, Alabama')
    expect(out.indexOf('Bees, AL')).toBeLessThan(out.indexOf('Bees, GA'))
  })
  it('are only the communities in a search of the whole country, whose results list the towns (#5825)', () => {
    const out = draw('bees', '', [town, community])
    expect(out).toContain('Bees, AL')
    expect(out).not.toContain('Bees, GA')
  })
  it('are not offered a second time under Nothing found', () => {
    const qc = new QueryClient()
    qc.setQueryData(['search-towns', 'bees'], [town, TOWN])
    const out = renderToStaticMarkup(<QueryClientProvider client={qc}><MemoryRouter><NothingFound q="bees" state="AL" city="Tuscaloosa" chips={[]} onWholeState={noop} onNationwide={noop} onClearAll={noop} /></MemoryRouter></QueryClientProvider>)
    expect(out).not.toContain('Bees, GA')
    expect(out).toContain('Beesville, AL')
  })
})

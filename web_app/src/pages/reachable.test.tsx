// #4255: the pages below were built and linked from nowhere. Each test fails when its way in is removed.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import { CommunityPageLine } from '../components/place/CommunityPageLink'
import ObituarySubmitPage, { NOTICES_CAN_BE_READ } from './ObituarySubmitPage'
import { SectionTeasers } from './town/TownFrontPage'

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, user: null }) }))

const place = { jurisdiction_id: 'testville_0100001', name: 'Testville' }
const render = (node: React.ReactNode, eligible?: boolean) => {
  const qc = new QueryClient()
  if (eligible != null) qc.setQueryData(['community-site', 'eligible', place.jurisdiction_id], eligible)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('pages a reader can now reach (#4255)', () => {
  it('a town’s front page links to who governs a home', () => {
    expect(render(<SectionTeasers place={place} />)).toContain('href="/who-governs"')
  })

  it('a town’s front page links to what is near a home (#4216)', () => {
    expect(render(<SectionTeasers place={place} />)).toContain('href="/near-home"')
  })

  it('a place with no website links to its free page; one with a website, or not checked yet, does not', () => {
    expect(render(<SectionTeasers place={place} />, true)).toContain('href="/community/testville_0100001"')
    expect(render(<SectionTeasers place={place} />, false)).not.toContain('/community/')
    expect(render(<SectionTeasers place={place} />)).not.toContain('href="/community/testville')
    expect(renderToStaticMarkup(<CommunityPageLine jurisdictionId="x" placeName="X" eligible={false} />)).toBe('')
  })

  it('a town’s front page hides decorative heading arrows from screen readers (#4782)', () => {
    const out = render(<SectionTeasers place={place} />)
    expect(out).toContain('Government <span aria-hidden="true">→</span>')
  })

  it('takes death notices now that /obituaries shows them (#3244)', () => {
    expect(NOTICES_CAN_BE_READ).toBe(true)
    const html = render(<ObituarySubmitPage />)
    expect(html).toContain('<form')
    expect(html).not.toContain('aren&#x27;t open yet')
  })
})

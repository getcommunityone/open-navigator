// @vitest-environment node
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => ({ live: [] }) }))
vi.mock('../hooks/useSearchSuggestions', () => ({ useSearchSuggestions: () => ({ panel: [], loading: false }) }))

import HeaderSearch, { HEADER_SEARCH_WORDS, LOOKING_FOR, zipHandOff } from './HeaderSearch'

const draw = (props: Partial<Parameters<typeof HeaderSearch>[0]> = {}) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <HeaderSearch place={{}} {...props} />
    </MemoryRouter>,
  )

describe('search by type', () => {
  it('offers the types in the order of the design, officials never as all persons', () => {
    expect(LOOKING_FOR.map((o) => o.label)).toEqual(['Officials', 'Meetings', 'Events', 'Decisions', 'Towns', 'Topics', 'Nonprofits'])
    expect(LOOKING_FOR.map((o) => o.params.types)).not.toContain('persons')
  })
})

describe('the box in the header', () => {
  const html = draw()
  it('keeps its class, its words and its icon button', () => {
    expect(html).toContain('<form role="search" class="sh-search">')
    expect(html).toContain(`placeholder="${HEADER_SEARCH_WORDS}"`)
    expect(html).toContain('aria-label="Run search"')
    expect(html).not.toContain('data-testid="home-hero-search"')
  })
})

describe('the same box in the band at the top of home (#5484)', () => {
  const html = draw({ variant: 'hero', placeholder: 'Town, ZIP, topic or decision', onZip: () => {} })
  it('is styled by the band, says what it takes and has the word Search on its button', () => {
    expect(html).toContain('class="hh-search"')
    expect(html).toContain('data-testid="home-hero-search"')
    expect(html).not.toContain('class="sh-search"')
    expect(html).toContain('placeholder="Town, ZIP, topic or decision"')
    expect(html).toMatch(/<button type="submit">Search<\/button>/)
  })
  it('keeps the type list and the place it searches', () => {
    expect(html).toContain('aria-label="Search by type"')
    expect(draw({ variant: 'hero', place: { stateCode: 'AL', city: 'Testville' } })).toContain('aria-label="Search Testville"')
    expect(html).toContain('aria-label="Search the whole country"')
  })
})

describe('a ZIP in the box', () => {
  it('is handed to the town lookup when the box takes one', () => {
    expect(zipHandOff('35401', 'all', true)).toBe('35401')
    expect(zipHandOff(' 35401 ', 'towns', true)).toBe('35401')
    // A ZIP+4 is cut to five digits: the last four narrow it to a street.
    expect(zipHandOff('35401-1234', 'all', true)).toBe('35401')
  })
  it('stays a search in the header, which takes none', () => {
    expect(zipHandOff('35401', 'all', false)).toBeNull()
  })
  it('stays a search when the reader chose a type other than towns', () => {
    for (const kind of ['meetings', 'officials', 'events', 'decisions', 'topics', 'nonprofits'] as const) expect(zipHandOff('35401', kind, true)).toBeNull()
  })
  it('is not read out of words, a year or a longer number', () => {
    for (const words of ['zoning', '2026', '354011', 'budget 35401', '']) expect(zipHandOff(words, 'all', true)).toBeNull()
  })
})

// @vitest-environment node
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../hooks/useTopicStories', () => ({ useTopicStories: () => ({ live: [] }) }))
vi.mock('../hooks/useSearchSuggestions', () => ({ townsKey: (t: string) => [t], useSearchSuggestions: () => ({ panel: [], loading: false }) }))
vi.mock('../hooks/useHeaderSearchCounts', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../hooks/useHeaderSearchCounts')>()
  return { ...actual, useHeaderSearchCounts: () => ({}) }
})

import HeaderSearch, { HEADER_SEARCH_WORDS, LOOKING_FOR, TypeChips, startTopic, submitAction, zipHandOff } from './HeaderSearch'

const draw = (props: Partial<Parameters<typeof HeaderSearch>[0]> = {}) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <HeaderSearch place={{}} {...props} />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('search by type', () => {
  it('offers the types in the order of the design, officials never as all persons', () => {
    expect(LOOKING_FOR.map((o) => o.label)).toEqual(['Officials', 'Meetings', 'Events', 'Decisions', 'Towns', 'Topics', 'Nonprofits'])
    expect(LOOKING_FOR.map((o) => o.params.types)).not.toContain('persons')
  })

  it('shows live counts beside chips, omits missing ones, keeps genuine 0, and puts no count on All (#5884)', () => {
    const html = renderToStaticMarkup(
      <TypeChips
        kind="meetings"
        counts={{ officials: 92058, meetings: 934, events: 0 }}
        onChoose={() => {}}
      />,
    )
    expect(html).toContain('>Officials <span class="ml-1.5 font-normal text-teal-900">92,058</span>')
    expect(html).toContain('>Meetings <span class="ml-1.5 font-normal text-white">934</span>')
    expect(html).toContain('>Events <span class="ml-1.5 font-normal text-teal-900">0</span>')
    // Unavailable counts are omitted rather than shown as 0.
    expect(html).toContain('>Decisions</button>')
    expect(html).toContain('>Nonprofits</button>')
    // "All" stays label-only.
    expect(html).toMatch(/>All<\/button>/)
  })
})

describe('the box in the header', () => {
  const html = draw()
  it('keeps its class, its words and its icon button', () => {
    expect(html).toContain('<form role="search" class="sh-search" data-kind="all">')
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
  it('starts with the words: no type list in either box, and nothing about types until one is chosen (#5817)', () => {
    for (const drawn of [html, draw()]) {
      expect(drawn).not.toContain('<select')
      expect(drawn).not.toContain('search-kind')
    }
  })
  it('names the box by what it takes and where it searches, so a screen reader hears that it takes a ZIP', () => {
    expect(html).toContain('aria-label="Town, ZIP, topic or decision. Searches the whole country"')
    expect(draw({ variant: 'hero', placeholder: 'Town, ZIP, topic or decision', place: { stateCode: 'AL', city: 'Testville' } })).toContain(
      'aria-label="Town, ZIP, topic or decision. Searches Testville"',
    )
    expect(draw({ variant: 'hero', placeholder: 'Town, ZIP, topic or decision', place: { stateCode: 'AL', city: '' } })).toContain('Searches Alabama"')
    // The header's box keeps its own name.
    expect(draw({ place: { stateCode: 'AL', city: 'Testville' } })).toContain('aria-label="Search Testville"')
  })
})

describe('what pressing Search does, in order', () => {
  const base = { query: '', kind: 'all', takesZip: true, highlighted: false } as const
  it('opens a highlighted suggestion first, even over a ZIP', () => {
    expect(submitAction({ ...base, query: '35401', highlighted: true })).toEqual({ do: 'pick' })
  })
  it('hands a ZIP to the town lookup, and searches nothing', () => {
    expect(submitAction({ ...base, query: '35401' })).toEqual({ do: 'zip', zip: '35401' })
    expect(submitAction({ ...base, query: '35401', kind: 'towns' })).toEqual({ do: 'zip', zip: '35401' })
  })
  it('searches a ZIP as words in the header, and under a type other than towns', () => {
    expect(submitAction({ ...base, query: '35401', takesZip: false })).toEqual({ do: 'search', words: '35401' })
    expect(submitAction({ ...base, query: '35401', kind: 'meetings' })).toEqual({ do: 'search', words: '35401' })
  })
  it('searches the words, trimmed', () => {
    expect(submitAction({ ...base, query: '  zoning  ' })).toEqual({ do: 'search', words: 'zoning' })
    expect(submitAction({ ...base, query: 'Mobile, AL' })).toEqual({ do: 'search', words: 'Mobile, AL' })
  })
  it('with no words, opens the chosen type’s list', () => {
    expect(submitAction({ ...base, kind: 'officials' })).toEqual({ do: 'search', words: '' })
  })
  it('with no words and no type, puts the cursor in the box, where the suggestions open', () => {
    expect(submitAction(base)).toEqual({ do: 'focus' })
    expect(submitAction({ ...base, query: '   ' })).toEqual({ do: 'focus' })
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

describe('a search from a topic’s page (#5252)', () => {
  it('starts on that topic for meetings and decisions, and never adds it to words the reader typed', () => {
    expect(startTopic('', 'meetings', 100018)).toBe(100018)
    expect(startTopic('', 'decisions', 100018)).toBe(100018)
    expect(startTopic('zoning', 'meetings', 100018)).toBeNull()
    expect(startTopic('', 'officials', 100018)).toBeNull()
    expect(startTopic('', 'meetings')).toBeNull()
  })
})

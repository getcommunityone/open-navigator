// #4762: the research page lists each work once, under the first way we use it, and says so plainly when it has none.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { ResearchWork } from '../api/research'
import Research, { ResearchList, sectionOf } from './Research'

// Shapes only: these values are test fixtures, never served.
function work(over: Partial<ResearchWork>): ResearchWork {
  return {
    research_work_id: 'w1',
    title: 'A paper',
    work_type: 'paper',
    year: '2023',
    venue: 'Venue',
    doi: '10.0/x',
    url: 'https://doi.org/10.0/x',
    license: null,
    bibtex: '@misc{w1}',
    authors: [{ research_author_id: 'a1', display_name: 'Ann Lee', orcid: null, author_role: 'author' }],
    uses: [{ use_kind: 'data', how_we_use: 'We load it.', used_on_path: '/stories' }],
    ...over,
  }
}

const render = (works: ResearchWork[]) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ResearchList works={works} />
    </MemoryRouter>,
  )

describe('Research page (#4762)', () => {
  it('shows title, authors, year, venue, how we use it, the site link, the DOI and a Cite button', () => {
    const html = render([work({})])
    for (const s of ['A paper', 'Ann Lee', '2023 · Venue', 'We load it.', 'href="/stories"', 'DOI 10.0/x', 'Cite (BibTeX)']) {
      expect(html).toContain(s)
    }
    expect(html).toContain('Data we load')
  })

  it('credits a research group to its founders, and shows no site link when a use has none', () => {
    const html = render([
      work({
        research_work_id: 'g1',
        work_type: 'research_group',
        year: null,
        venue: null,
        doi: null,
        authors: [{ research_author_id: 'f1', display_name: 'Cy Day', orcid: null, author_role: 'founder' }],
        uses: [{ use_kind: 'method', how_we_use: 'We follow it.', used_on_path: null }],
      }),
    ])
    expect(html).toContain('Founded by Cy Day')
    expect(html).toContain('Methods we follow')
    expect(html).not.toContain('See it on the site')
  })

  it('lists a work once, under the first way we use it', () => {
    const both = work({
      uses: [
        { use_kind: 'cited', how_we_use: 'We cite it.', used_on_path: null },
        { use_kind: 'method', how_we_use: 'We follow it.', used_on_path: null },
      ],
    })
    expect(sectionOf(both)).toBe('method')
    expect(render([both]).match(/data-testid="research-work"/g)).toHaveLength(1)
  })

  it('says the list is unavailable instead of showing anything made up', () => {
    expect(render([])).toContain('The research list isn&#x27;t available right now.')
  })

  it('links to /partners instead of Chat & Contact (#4768)', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <Research />
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('href="/partners"')
    expect(html).not.toContain('href="/chat"')
  })
})

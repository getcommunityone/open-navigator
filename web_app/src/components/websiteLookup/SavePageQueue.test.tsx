// #2767: the "Save a page" queue shows one task at a time: its link, what to look for, the paste box and progress.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import SavePageQueue from './SavePageQueue'
import type { SavePageView } from '../../api/websiteLookup'

function render(view: SavePageView): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['admin', 'website-lookup', 'save-page', { mode: 'next', after: 0 }], view)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <SavePageQueue onBack={() => {}} />
    </QueryClientProvider>,
  )
}

const progress = { done: 1, skipped: 0, todo: 2, total: 3 }

describe('SavePageQueue', () => {
  it('shows the task to save with its link, what to look for, the paste box and progress', () => {
    const html = render({
      task: {
        task_id: 4, url: 'https://boroughs.org/dir', state_code: 'PA', kind: 'state_directory', reason: 'error: bot check',
        status: 'todo', look_for: 'The directory list of member places.', saved_path: null, links_found: null, submitted_at: null,
      },
      progress,
    })
    expect(html).toContain('href="https://boroughs.org/dir"')
    expect(html).toContain('The directory list of member places.')
    expect(html).toContain('textarea')
    expect(html).toContain('Skip')
    expect(html).toContain('1 done · 0 skipped · 2 to do (of 3)')
  })

  it('shows what a saved page yielded and no paste box', () => {
    const html = render({
      task: {
        task_id: 4, url: 'https://boroughs.org/dir', state_code: 'PA', kind: 'state_directory', reason: null,
        status: 'done', look_for: 'x', saved_path: 'data/cache/x.html', links_found: 42, submitted_at: '2026-12-16T00:00:00Z',
      },
      progress,
    })
    expect(html).toContain('Saved: 42 links found on the page.')
    expect(html).not.toContain('textarea')
  })

  it('after a save, lists the places its links name, and says so when none matched (#2767)', () => {
    const done = {
      task_id: 4, url: 'https://boroughs.org/dir', state_code: 'ZZ', kind: 'state_directory', reason: null,
      status: 'done', look_for: 'x', saved_path: 'data/cache/x.html', links_found: 2, submitted_at: '2026-12-16T00:00:00Z',
    }
    // Test-only places: nothing here is served.
    const html = render({
      task: done,
      progress,
      matched_places: [
        { jurisdiction_id: 'testville_zz', name: 'Testville', link_url: 'https://testville.example/' },
        { jurisdiction_id: 'bad_zz', name: 'Badtown', link_url: 'javascript:alert(1)' },
      ],
    })
    expect(html).toContain('Its links name 2 places in ZZ:')
    expect(html).toContain('href="https://testville.example/"')
    expect(html).toContain('Badtown')
    expect(html).not.toContain('href="javascript:')
    expect(render({ task: done, progress, matched_places: [] })).toContain('Its links name no city, town or county in ZZ we could match.')
    expect(render({ task: done, progress })).not.toContain('save-page-matches')
  })

  it('never links a non-http URL', () => {
    const html = render({
      task: {
        task_id: 5, url: 'javascript:alert(1)', state_code: null, kind: 'league', reason: null,
        status: 'todo', look_for: 'x', saved_path: null, links_found: null, submitted_at: null,
      },
      progress,
    })
    expect(html).not.toContain('href="javascript:')
  })

  it('says when nothing is left to save', () => {
    expect(render({ task: null, progress: { done: 3, skipped: 0, todo: 0, total: 3 } })).toContain('No pages left to save.')
  })

  it('a government website can be given its right address, with the other one we hold on offer (#5754)', () => {
    const task = {
      task_id: 7, url: 'http://old.example/', state_code: 'ZZ', kind: 'government_site', reason: null, status: 'todo',
      look_for: 'x', saved_path: null, links_found: null, submitted_at: null, other_url: 'https://new.example/',
    }
    const html = render({ task, progress })
    expect(html).toContain('Use this address')
    expect(html).toContain('href="https://new.example/"')
    expect(render({ task: { ...task, kind: 'league' }, progress })).not.toContain('Use this address')
    expect(render({ task: { ...task, status: 'done', correct_url: 'https://new.example/' }, progress })).toContain(
      'the official website is https://new.example/',
    )
  })
})

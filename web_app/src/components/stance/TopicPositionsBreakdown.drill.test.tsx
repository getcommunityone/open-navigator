import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { afterEach, describe, expect, it, vi } from 'vitest'
import TopicPositionsBreakdown from './TopicPositionsBreakdown'
import { KpiDrillSheet, drillSummary } from './KpiDrill'
import { barDrill, drillKey, fetchDrillPage, type DrillKind, type DrillPage } from '../../api/storyDrill'
import { GENERIC_POSITIONS } from '../../utils/topicPositions'
import api from '../../lib/api'

// Test-only numbers and rows (#1292): nothing here is served by the app.
const counts = { meetings: 60, read: 60, for: 21, against: 30, split: 0, silent: 9 }
const drill = { topic: 'short-term-rentals', side: 'public', proposition: null, scope: { stateCode: 'ZZ', city: null } }

function wrap(node: React.ReactNode, qc = new QueryClient()) {
  return (
    <QueryClientProvider client={qc}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>
  )
}

afterEach(() => vi.restoreAllMocks())

describe('"Who spoke" bar drills (#1292)', () => {
  it('each non-zero bar number is a button only when the story passes a drill', () => {
    const plain = renderToStaticMarkup(wrap(<TopicPositionsBreakdown counts={counts} words={GENERIC_POSITIONS} scopeLabel="Testland" />))
    expect(plain).not.toContain('<button')
    const html = renderToStaticMarkup(
      wrap(<TopicPositionsBreakdown counts={counts} words={GENERIC_POSITIONS} scopeLabel="Testland" drill={drill} />),
    )
    // Three bars drawn (split is 0, so it has no row), each number a button.
    expect(html.match(/<button/g)?.length).toBe(3)
    expect(html).toContain('>30<')
    expect(html).toContain('>21<')
    expect(html).toContain('>9<')
  })

  it('a bar opens the list for its reading, scope, side and proposition', async () => {
    const get = vi.spyOn(api, 'get').mockResolvedValue({ data: { total: 30, items: [], reading: 'against' }, status: 200, statusText: 'OK' } as never)
    const d = barDrill(drill, 'against')
    expect(d).toEqual({ kind: 'readings', topic: 'short-term-rentals', reading: 'against', side: 'public', proposition: null })
    const page = await fetchDrillPage(d, drill.scope, 0)
    expect(get).toHaveBeenCalledWith('/topics/short-term-rentals/meetings-by-reading', {
      params: { state: 'ZZ', limit: '25', offset: '0', reading: 'against', side: 'public' },
    })
    // The list's total is the endpoint's, the same number as the bar.
    expect(page.total).toBe(counts.against)
  })

  it('sends the proposition the bars were read with', async () => {
    const get = vi.spyOn(api, 'get').mockResolvedValue({ data: { total: 0, items: [] }, status: 200, statusText: 'OK' } as never)
    const d: DrillKind = { kind: 'readings', topic: 'guns', reading: 'split', side: 'council', proposition: 'guns.p2-siting' }
    await fetchDrillPage(d, { stateCode: 'ZZ', city: 'Testville' }, 25)
    expect(get).toHaveBeenCalledWith('/topics/guns/meetings-by-reading', {
      params: { state: 'ZZ', city: 'Testville', limit: '25', offset: '25', reading: 'split', side: 'council', proposition: 'guns.p2-siting' },
    })
  })

  it('the list says its total, which is the bar, and links each meeting', () => {
    const d: DrillKind = { kind: 'readings', topic: 'short-term-rentals', reading: 'for', side: 'public' }
    const page: DrillPage = {
      kind: 'readings',
      total: 2,
      available: true,
      items: [
        { video_id: 'abcdefghijk', title: 'Regular meeting', date: '2026-03-04', jurisdiction_name: 'Testville', state_code: 'ZZ' },
        { video_id: 'openpublica:42', title: null, date: null, jurisdiction_name: 'Otherville', state_code: 'ZZ' },
      ],
    }
    expect(drillSummary(d, page, 'Testland')).toBe('2 meetings · Testland · each link opens the whole meeting the AI read')
    const scope = { stateCode: 'ZZ', city: null }
    const qc = new QueryClient()
    qc.setQueryData(drillKey(d, scope), { pages: [page], pageParams: [0] })
    const html = renderToStaticMarkup(
      wrap(<KpiDrillSheet id="s" drill={d} title="Wanted to allow" scope={scope} scopeLabel="Testland" onClose={() => {}} />, qc),
    )
    expect(html).toContain('data-total="2"')
    expect(html).toContain('Regular meeting')
    expect(html).toContain('Testville, ZZ · 2026-03-04')
    expect(html).toContain('href="/meetings/video/abcdefghijk"')
    // No title on record: the place is the title; nothing is made up.
    expect(html).toContain('Otherville, ZZ')
    expect(html).toContain('href="/meetings/openpublica/42"')
    expect(html).toContain('All 2 shown.')
  })

  it('a different reading, side or proposition is its own cached list', () => {
    const base: DrillKind = { kind: 'readings', topic: 't', reading: 'for', side: 'public' }
    const scope = { stateCode: 'ZZ' }
    const keys = [
      base,
      { ...base, reading: 'against' as const },
      { ...base, side: 'council' },
      { ...base, proposition: 't.p2' },
    ].map((d) => JSON.stringify(drillKey(d, scope)))
    expect(new Set(keys).size).toBe(4)
  })
})

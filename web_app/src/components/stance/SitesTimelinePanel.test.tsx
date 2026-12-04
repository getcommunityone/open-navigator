import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import SitesTimelinePanel from './SitesTimelinePanel'
import type { SitesTimelineResponse } from '../../api/sitesTimeline'

// Test-only shape: nothing here is served by the app.
const years = [2020, 2021, 2022, 2023, 2024, 2025, 2026, 2027, 2028].map((y) => ({ year: String(y), total: 30, operating: 20, planned: 10, undated: 0, is_future: y > 2026 }))
const res = { scope: { level: 'national' }, available: true, current_year: '2026', total: 30, dated: 30, undated: 0, unplaced: 0, sites: [], years } as unknown as SitesTimelineResponse

const render = (reduced: boolean) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <SitesTimelinePanel res={res} scopeLabel="National" active reduced={reduced} />
    </QueryClientProvider>,
  )

describe('SitesTimelinePanel (#1698)', () => {
  it('opens paused on the latest real year, with a Play control and no Pause', () => {
    const html = render(false)
    expect(html).toContain('aria-label="Play the years"')
    expect(html).not.toContain('aria-label="Pause"')
    expect(html).toContain('aria-valuetext="2026"')
    expect(html).toContain('value="2026"')
  })
  it('names the year controls Earlier year and Later year', () => {
    const html = render(false)
    expect(html).toContain('aria-label="Earlier year"')
    expect(html).toContain('aria-label="Later year"')
    expect(html).not.toMatch(/aria-label="(Previous|Next) year"/)
  })
  it('has no Play control under reduced motion', () => {
    expect(render(true)).not.toContain('Play the years')
  })
})

import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { calloutPlacement, calloutKpis } from './calloutPlacement'
import { HomeKpiRows } from './HomeOutcomesScroller'

describe('the home numbers card (#2631)', () => {
  it('on desktop with the page column it sits in the column, never absolutely over the map', () => {
    const p = calloutPlacement({ phone: false, hasSlot: true, inSlot: true })
    expect(p.inColumn).toBe(true)
    expect(p.overMap).toBe(false)
    expect(p.className).not.toContain('md:absolute')
  })
  it('only a page with no column puts it over the map', () => {
    expect(calloutPlacement({ phone: false, hasSlot: false, inSlot: false }).className).toContain('md:absolute')
  })
  it('a hovered county, state or neighbouring state keeps the KPI rows of the drilled state', () => {
    const rows = <div data-kpis="" />
    expect(calloutKpis('AL', rows)).toBe(rows)
    expect(calloutKpis(null, rows)).toBeNull()
  })
  it('the rows say whose they are', () => {
    const qc = new QueryClient()
    const out = (city: string | null) =>
      renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <MemoryRouter>
            <HomeKpiRows topic="data-centers" subject="data centers" stateCode="AL" city={city} label="Alabama" dataCenterStory />
          </MemoryRouter>
        </QueryClientProvider>,
      )
    expect(out(null)).toContain('What happens next · Alabama')
    // The rows' own lines name the same label, so a place that stepped up to its state says the state.
    expect(out('Tuscaloosa')).toContain('What happens next · Alabama')
  })
})

describe('the drilled numbers card in the column has no box, like the national rows (#3107)', () => {
  it('in the column the card adds no border, shadow or padding', () => {
    expect(calloutPlacement({ phone: false, hasSlot: true, inSlot: true }).className).toBe('')
  })
})

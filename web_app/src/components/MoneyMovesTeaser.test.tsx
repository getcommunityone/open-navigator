// @vitest-environment node
// The Government spending box on Home (#5482): its text keeps room in a narrow column. The figures are test stand-ins.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(async () => ({ data: {} })) } }))
vi.mock('./FollowTheMoney', () => ({ default: () => null }))

import MoneyMovesTeaser from './MoneyMovesTeaser'

const lens = { head_amount: 'TEST-AMOUNT', head_label: 'in test decisions', count_label: '2 decisions', placeholder: false }

function draw(): string {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  qc.setQueryData(['money-flow', true, undefined, undefined, undefined, undefined, undefined], {
    location_label: 'the U.S.',
    lenses: { spending: lens, grants: lens, economy: lens, government: lens },
  })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MoneyMovesTeaser national placeLabel="the U.S." />
    </QueryClientProvider>,
  )
}

describe('the Government spending box in a narrow column', () => {
  it('gives its text a width to ask for, so the button wraps under it and the text is never squeezed', () => {
    const html = draw()
    const text = html.match(/<div style="([^"]*)" data-testid="money-teaser-text">/)
    expect(text).not.toBeNull()
    // A basis of 0 (`flex: 1`) never asks for room, so the row never wraps: that was the squeeze.
    expect(text![1]).toContain('flex:1 1 180px')
    expect(text![1]).not.toMatch(/flex:1(;|$)/)
    // The row wraps, and the button keeps its own width.
    expect(html).toMatch(/<div style="display:flex;[^"]*flex-wrap:wrap/)
    expect(html).toMatch(/<button[^>]*style="[^"]*flex-shrink:0[^"]*white-space:nowrap[^"]*"[^>]*>Explore the flows →<\/button>/)
  })

  it('makes the button tall enough for a finger', () => {
    expect(draw()).toMatch(/<button[^>]*style="[^"]*min-height:44px[^"]*"[^>]*>Explore the flows →<\/button>/)
  })

  it('shows the figure the server gave, and nothing made up', () => {
    const html = draw()
    expect(html).toContain('TEST-AMOUNT')
    expect(html).toContain('2 decisions')
  })
})

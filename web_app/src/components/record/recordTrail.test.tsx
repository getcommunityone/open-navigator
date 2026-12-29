// Back and the "On this page" links (#5569): a jump on the page never loses the way back.
import type { ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import OnThisPage from './OnThisPage'
import { backTo } from './RecordTrail'

vi.mock('react-router-dom', () => ({
  useLocation: () => ({ search: '?t=754' }),
  useNavigate: () => () => {},
  Link: ({ to, replace, children }: { to: { search: string; hash: string }; replace?: boolean; children: ReactNode }) => (
    <a href={`${to.search}#${to.hash}`} data-replace={String(Boolean(replace))}>{children}</a>
  ),
}))

describe('Back', () => {
  it('goes to the page before this one, or to search when this is the first', () => {
    expect(backTo(3)).toBe(-1)
    expect(backTo(0)).toBe('/search')
  })
})

describe('On this page', () => {
  it('jumps through the router and adds no step to the history, so Back still leaves the page', () => {
    const html = renderToStaticMarkup(<OnThisPage parts={[{ id: 'summary', label: 'Summary' }, { id: 'transcript', label: 'Transcript' }]} />)
    expect(html).toContain('<a href="?t=754#summary" data-replace="true">Summary</a>')
    expect(html).toContain('<a href="?t=754#transcript" data-replace="true">Transcript</a>')
  })

  it('is left out when the page has one part', () => {
    expect(renderToStaticMarkup(<OnThisPage parts={[{ id: 'summary', label: 'Summary' }]} />)).toBe('')
  })
})

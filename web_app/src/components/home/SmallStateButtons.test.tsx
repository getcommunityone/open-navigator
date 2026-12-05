import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import SmallStateButtons from './SmallStateButtons'
import { PHONE_MAP_PX, type StateBox } from './smallStates'

// Test-only geometry: nothing here is served by the app. The view box is 983 units wide.
const VB = 983
const boxes: StateBox[] = [
  { code: 'RI', bbox: [0, 0, 50, 60] }, // 16.6 x 20 px at 327
  { code: 'DC', bbox: [0, 0, 20, 20] },
  { code: 'IL', bbox: [0, 0, 70, 200] }, // 23.3 px wide at 327, 25 at 360
  { code: 'TX', bbox: [0, 0, 300, 300] },
]
const names: Record<string, string> = { RI: 'Rhode Island', DC: 'District of Columbia', IL: 'Illinois', TX: 'Texas' }
const nameOf = (c: string) => names[c] ?? c
const render = (extra: Partial<Parameters<typeof SmallStateButtons>[0]> = {}) =>
  renderToStaticMarkup(<SmallStateButtons boxes={boxes} viewBoxWidth={VB} nameOf={nameOf} onPick={() => {}} {...extra} />)

describe('SmallStateButtons (#1690): a disclosure listing the states too small to tap', () => {
  it('starts closed: a real toggle, aria-expanded false, the list hidden', () => {
    const html = render()
    expect(html).toContain('data-testid="small-state-toggle"')
    expect(html).toMatch(/<button[^>]*type="button"[^>]*data-testid="small-state-toggle"|<button[^>]*data-testid="small-state-toggle"[^>]*type="button"/)
    expect(html).toContain('aria-expanded="false"')
    expect(html).toContain('States that are small on this map')
    expect(html).toMatch(/aria-controls="([^"]+)"/)
    const id = /aria-controls="([^"]+)"/.exec(html)![1]
    expect(html).toContain(`id="${id}"`)
    expect(html).toMatch(/<div[^>]*data-testid="small-state-row"[^>]*hidden/)
  })
  it('hides the mark from assistive technology', () => {
    expect(render()).toMatch(/<span aria-hidden="true"[^>]*>▾<\/span>/)
    expect(render({ defaultOpen: true })).toMatch(/<span aria-hidden="true"[^>]*>▴<\/span>/)
  })
  it('open: aria-expanded true, a group named by the toggle (no second label) with one real button per small state', () => {
    const html = render({ defaultOpen: true })
    expect(html).toContain('aria-expanded="true"')
    expect(html).not.toMatch(/data-testid="small-state-row"[^>]*hidden/)
    expect(html).toContain('role="group"')
    // The toggle's words are the group's name; they are not printed again inside the list.
    expect(html).not.toContain('Small on this map')
    expect(html.match(/States that are small on this map/g)).toHaveLength(1)
    const toggleId = /<button[^>]*id="([^"]+)"[^>]*data-testid="small-state-toggle"|<button[^>]*data-testid="small-state-toggle"[^>]*id="([^"]+)"/.exec(html)
    const id = toggleId?.[1] ?? toggleId?.[2]
    expect(id).toBeTruthy()
    expect(html).toContain(`aria-labelledby="${id}"`)
    expect(html.match(/data-small-state="/g)).toHaveLength(2 + 1)
    expect(html).toContain('aria-label="Open the Rhode Island story"')
    expect(html).toContain('>District of Columbia<')
    expect(html).not.toContain('data-small-state="TX"')
  })
  it('lists the states in name order', () => {
    const html = render({ defaultOpen: true })
    expect(html.indexOf('data-small-state="DC"')).toBeLessThan(html.indexOf('data-small-state="IL"'))
    expect(html.indexOf('data-small-state="IL"')).toBeLessThan(html.indexOf('data-small-state="RI"'))
  })
  it('uses the width it is given: a wider map lists fewer states, none given uses the phone reference', () => {
    const at = (w?: number) => (render({ defaultOpen: true, drawnWidthPx: w }).match(/data-small-state="/g) ?? []).length
    expect(at(PHONE_MAP_PX)).toBe(3)
    expect(at(undefined)).toBe(at(PHONE_MAP_PX))
    expect(at(400)).toBe(2) // Illinois (70 units) is 28px wide
    expect(at(2000)).toBe(0)
  })
  it('renders nothing when no state is small', () => {
    expect(render({ drawnWidthPx: 2000 })).toBe('')
  })
})

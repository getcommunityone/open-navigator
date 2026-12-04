import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { MapCardSlotProvider, useMapCardSlot } from './MapCardSlot'
import StoryScreenFrame from './StoryScreenFrame'

// Test-only stand-ins for elements: the hook only passes them through.
const a = { id: 'from-context' } as unknown as HTMLElement
const b = { id: 'from-prop' } as unknown as HTMLElement

function Probe({ prop }: { prop?: HTMLElement | null }) {
  const el = useMapCardSlot(prop)
  return <i data-got={el ? (el as unknown as { id: string }).id : 'none'} />
}

describe('useMapCardSlot (#1768)', () => {
  it('is null with no prop and no screen', () => {
    expect(renderToStaticMarkup(<Probe />)).toContain('data-got="none"')
  })
  it("gives the screen's place when there is no prop", () => {
    expect(renderToStaticMarkup(<MapCardSlotProvider value={a}><Probe /></MapCardSlotProvider>)).toContain('data-got="from-context"')
  })
  it("prefers the page's own prop over the screen's place", () => {
    expect(renderToStaticMarkup(<MapCardSlotProvider value={a}><Probe prop={b} /></MapCardSlotProvider>)).toContain('data-got="from-prop"')
  })
})

describe('StoryScreenFrame card slot (#1768)', () => {
  it('draws one empty place for the card in the text column, after its children', () => {
    const html = renderToStaticMarkup(
      <MemoryRouter>
        <StoryScreenFrame id="x" index={0} active eyebrow="Overview" headline="H" context="C" nextLabel={null} onNext={() => {}} right={<i />}>
          <b data-child="" />
        </StoryScreenFrame>
      </MemoryRouter>,
    )
    const left = html.slice(html.indexOf('stance-left'), html.indexOf('stance-right'))
    expect(left).toContain('<div class="stance-card-slot"></div>')
    expect(html.split('stance-card-slot').length - 1).toBe(1)
    expect(left.indexOf('data-child')).toBeLessThan(left.indexOf('stance-card-slot'))
  })
})

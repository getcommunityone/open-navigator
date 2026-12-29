import { readFileSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { isValidElement, type ReactElement, type ReactNode } from 'react'
import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import MapKindSwitch, { mapKindOf, type MapKind } from './MapKindSwitch'

/** The props of every button the switch draws, in order, so a test can press one. */
function buttons(node: ReactNode): Record<string, unknown>[] {
  if (Array.isArray(node)) return node.flatMap(buttons)
  if (!isValidElement(node)) return []
  const el = node as ReactElement<Record<string, unknown>>
  const below = buttons(el.props.children as ReactNode)
  return el.type === 'button' ? [el.props, ...below] : below
}

const press = (kind: MapKind, target: MapKind) => {
  const onPick = vi.fn()
  const drawn = buttons(MapKindSwitch({ kind, onPick }))
  const button = drawn.find((b) => b['data-testid'] === `map-kind-${target}`)
  ;(button?.onClick as () => void)()
  return onPick
}

describe('MapKindSwitch (#5508)', () => {
  it('offers the two kinds of map by name, local government first', () => {
    const html = renderToStaticMarkup(<MapKindSwitch kind="community" onPick={() => {}} />)
    expect(html).toContain('role="group"')
    expect(html).toContain('aria-label="What the map shows"')
    expect(html.indexOf('Local government')).toBeGreaterThan(-1)
    expect(html.indexOf('Community data')).toBeGreaterThan(html.indexOf('Local government'))
    expect(html.match(/<button/g)).toHaveLength(2)
  })

  it('marks the kind on screen as pressed, and only that one', () => {
    for (const kind of ['government', 'community'] as const) {
      const drawn = buttons(MapKindSwitch({ kind, onPick: () => {} }))
      expect(drawn.map((b) => [b['data-testid'], b['aria-pressed']])).toEqual([
        ['map-kind-government', kind === 'government'],
        ['map-kind-community', kind === 'community'],
      ])
    }
  })

  it('sends the other kind when its button is pressed', () => {
    expect(press('community', 'government')).toHaveBeenCalledExactlyOnceWith('government')
    expect(press('government', 'community')).toHaveBeenCalledExactlyOnceWith('community')
  })

  it('does nothing when the pressed button is pressed again', () => {
    expect(press('community', 'community')).not.toHaveBeenCalled()
    expect(press('government', 'government')).not.toHaveBeenCalled()
  })

  it('is tall enough for a thumb on a phone', () => {
    const html = renderToStaticMarkup(<MapKindSwitch kind="community" onPick={() => {}} />)
    expect(html.match(/min-h-11/g)).toHaveLength(2)
  })
})

describe('mapKindOf (#5508)', () => {
  const kind = (search: string) => mapKindOf(new URLSearchParams(search))

  it('reads a meeting topic or the camera locations as local government', () => {
    expect(kind('meeting=data-centers')).toBe('government')
    expect(kind('meeting=traffic-safety&proposition=add-speed-cameras&map_state=AL')).toBe('government')
    expect(kind('cameras=1')).toBe('government')
  })

  it('reads everything else as community data', () => {
    expect(kind('')).toBe('community')
    expect(kind('show=counties')).toBe('community')
    expect(kind('meeting=not-a-topic')).toBe('community')
    expect(kind('cameras=0')).toBe('community')
  })
})

describe('the map page draws the switch for both kinds of map (#5508)', () => {
  const page = readFileSync(fileURLToPath(new URL('../../pages/CensusDrilldownMapPage.tsx', import.meta.url)), 'utf8')

  it('draws it in the meeting view and in the Census view', () => {
    expect(page.match(/\{kindSwitch\}/g)).toHaveLength(2)
    expect(page).toMatch(/<MapKindSwitch kind=\{mapKindOf\(searchParams\)\} onPick=\{onPickKind\} \/>/)
  })

  it('opens the first topic for local government and the Census measure for community data', () => {
    expect(page).toMatch(/kind === 'government'\) onPickMeeting\(MEETING_TOPICS\[0\]\.slug, null\)/)
    expect(page).toMatch(/else onMetricChange\(metricSlug\)/)
  })

  it('no longer needs the lone Census measures link, and keeps the topics list under local government only', () => {
    expect(page).not.toMatch(/>\s*Census measures\s*</)
    expect(page.match(/<SmallScreenTopics>/g)).toHaveLength(1)
  })
})

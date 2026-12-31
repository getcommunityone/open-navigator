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
  it('offers the two kinds of map by name, local issues first (#5631: a data center is not a government)', () => {
    const html = renderToStaticMarkup(<MapKindSwitch kind="community" onPick={() => {}} />)
    expect(html).toContain('role="group"')
    expect(html).toContain('aria-label="What the map shows"')
    expect(html.indexOf('Local issues')).toBeGreaterThan(-1)
    expect(html.indexOf('Community data')).toBeGreaterThan(html.indexOf('Local issues'))
    expect(html).not.toContain('Local government')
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

  it('is tall enough for a thumb on a phone and a tablet, and smaller only beside the list on a computer', () => {
    const html = renderToStaticMarkup(<MapKindSwitch kind="community" onPick={() => {}} />)
    // The plain class, not one behind a width such as sm:min-h-11, which would leave a phone short.
    expect(html.match(/(?<![\w:-])min-h-11(?![\w-])/g)).toHaveLength(2)
    expect(html.match(/(?<![\w-])xl:min-h-9(?![\w-])/g)).toHaveLength(2)
    expect(html).not.toMatch(/(?<![\w-])(sm|md|lg):min-h-/)
  })

  it('clips nothing, so the keyboard focus outline shows whole around a button', () => {
    const html = renderToStaticMarkup(<MapKindSwitch kind="community" onPick={() => {}} />)
    expect(html).not.toContain('overflow-hidden')
    expect(html.match(/focus-visible:z-10/g)).toHaveLength(2)
  })
})

describe('mapKindOf (#5508)', () => {
  const kind = (search: string) => mapKindOf(new URLSearchParams(search))

  it('reads a meeting topic or a map of places as local issues', () => {
    expect(kind('meeting=data-centers')).toBe('government')
    expect(kind('meeting=traffic-safety&proposition=add-speed-cameras&map_state=AL')).toBe('government')
    expect(kind('cameras=1')).toBe('government')
    expect(kind('places=sites&map_state=VA')).toBe('government')
  })

  it('reads everything else as community data', () => {
    expect(kind('')).toBe('community')
    expect(kind('show=counties')).toBe('community')
    expect(kind('meeting=not-a-topic')).toBe('community')
    expect(kind('cameras=0')).toBe('community')
    expect(kind('places=churches')).toBe('community')
  })
})

describe('the map page draws the switch for both kinds of map (#5508)', () => {
  const page = readFileSync(fileURLToPath(new URL('../../pages/CensusDrilldownMapPage.tsx', import.meta.url)), 'utf8')

  // The page has two returns: the local issues view, then the Census view.
  const start = page.indexOf('if (meeting || places) {\n    return (')
  const censusReturn = page.indexOf('\n  return (', start)
  const meetingView = page.slice(start, censusReturn)
  const censusView = page.slice(censusReturn)

  it('finds both views in the page', () => {
    expect(start).toBeGreaterThan(-1)
    expect(censusReturn).toBeGreaterThan(start)
  })

  it('draws it as the first row of the meeting view and of the Census view', () => {
    expect(page.match(/<MapTopRow kind=\{kindSwitch\}/g)).toHaveLength(2)
    expect(page).toMatch(/<MapKindSwitch kind=\{mapKindOf\(searchParams\)\} onPick=\{onPickKind\} \/>/)
    expect(meetingView).toMatch(/^if \(meeting \|\| places\) \{\s*return \(\s*<div className="[^"]*">\s*<MapTopRow kind=\{kindSwitch\}/)
    expect(censusView).toMatch(/^\s*return \(\s*<div className="[^"]*">\s*<MapTopRow kind=\{kindSwitch\}/)
  })

  it('opens the first topic for local government and the Census measure for community data', () => {
    expect(page).toMatch(/kind === 'government'\) onPickMeeting\(MEETING_TOPICS\[0\]\.slug, null\)/)
    expect(page).toMatch(/else onMetricChange\(metricSlug\)/)
  })

  it('no longer needs the lone Census measures link', () => {
    expect(page).not.toMatch(/>\s*Census measures\s*</)
  })

  it('keeps the topics list in the meeting view, above its map, and out of the Census view', () => {
    const list = meetingView.indexOf('{meetingGroup()}</SmallScreenTopics>')
    expect(list).toBeGreaterThan(meetingView.indexOf('{kindSwitch}'))
    expect(list).toBeLessThan(meetingView.indexOf('<MeetingTopicView'))
    expect(censusView).not.toContain('<SmallScreenTopics')
  })
})

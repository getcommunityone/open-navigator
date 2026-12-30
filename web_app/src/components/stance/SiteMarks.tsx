import { useMemo, type KeyboardEvent, type MouseEvent } from 'react'
import { CLUSTER_FILL, MARK_STYLE, markPath, siteMark, pointsBox, type SiteBox, STATE_BUBBLE_FILL, clusterRadius, clusterSites, clusterTitle, siteTitle, stateBubbleTitle, type MapSite, type SiteStatus, type StateSiteBubble } from './siteMarkers'

export interface SiteMark {
  site: MapSite & { status: SiteStatus }
  x: number
  y: number
}

/**
 * Data center sites on a map (#2233, #2245): sites close together become one numbered bubble (the Data explorer's place
 * clusters: a filled circle, the count in white, a white border and a soft shadow); a site on its own keeps its status
 * diamond. `unit` is the map's grid step; `near` is how many steps apart two sites can be and still cluster.
 */
/** #2886: single-site marks drawn half again as big as before (about 10 px was hard to find on a state map). */
export const MARK_SCALE = 1.5

export default function SiteMarks({ marks, unit, near, onPick, onHover, onCluster }: { marks: readonly SiteMark[]; unit: number; near: number; onPick?: (sites: MapSite[]) => void; onHover?: (sites: MapSite[] | null) => void; onCluster?: (sites: MapSite[], box: SiteBox) => void }) {
  const clusters = useMemo(() => clusterSites(marks, unit * near), [marks, unit, near])
  const shadowId = 'site-cluster-shadow'
  // #2483: a mark opens its sites' card and the click stops there, so the county under it is never picked or drilled.
  // #2641: a cluster click can zoom (onCluster) instead of opening the list; the parent decides when a zoom would help.
  const handlers = (sites: MapSite[], label: string, box?: SiteBox | null) => {
    const act = () => (box && onCluster ? onCluster(sites, box) : onPick?.(sites))
    if (!onPick && !onHover && !onCluster) return {}
    return {
      tabIndex: 0,
      role: 'button' as const,
      'aria-label': label,
      onClick: (e: MouseEvent) => {
        e.stopPropagation()
        act()
      },
      onKeyDown: (e: KeyboardEvent) => {
        if (e.key !== 'Enter' && e.key !== ' ') return
        e.preventDefault()
        e.stopPropagation()
        act()
      },
      onMouseEnter: () => onHover?.(sites),
      onMouseLeave: () => onHover?.(null),
      onFocus: () => onHover?.(sites),
      onBlur: () => onHover?.(null),
    }
  }
  const pointer = onPick || onHover || onCluster ? { cursor: 'pointer' } : {}
  return (
    <g data-sites-layer="">
      <defs>
        <filter id={shadowId} x="-50%" y="-50%" width="200%" height="200%">
          <feDropShadow dx="0" dy={unit * 0.15} stdDeviation={unit * 0.25} floodColor="#000000" floodOpacity="0.35" />
        </filter>
      </defs>
      {clusters.map((c) => {
        if (c.members.length === 1) {
          const { site, x, y } = c.members[0]!
          const mark = siteMark(site)
          const st = MARK_STYLE[mark]
          const h = unit * 0.9 * MARK_SCALE
          return (
            <path key={site.id} data-mark="" style={{ ...pointer, transformOrigin: `${x}px ${y}px` }} data-site={site.status} data-site-mark={mark} {...handlers([site], siteTitle(site))} d={markPath(st.shape, x, y, h)} fill={st.fill} stroke={st.stroke} strokeWidth={unit * 0.3} strokeLinejoin="round" filter={`url(#${shadowId})`}>
              <title>{siteTitle(site)}</title>
            </path>
          )
        }
        const r = clusterRadius(c.members.length, unit)
        return (
          <g key={c.members[0]!.site.id} data-mark="" style={{ ...pointer, transformOrigin: `${c.x}px ${c.y}px` }} data-site-cluster={c.members.length} {...handlers(c.members.map((m) => m.site), clusterTitle(c), pointsBox(c.members))}>
            <circle cx={c.x} cy={c.y} r={r} fill={CLUSTER_FILL} stroke="#ffffff" strokeWidth={unit * 0.35} filter={`url(#${shadowId})`}>
              <title>{clusterTitle(c)}</title>
            </circle>
            <text x={c.x} y={c.y} textAnchor="middle" dominantBaseline="central" fill="#ffffff" pointerEvents="none" style={{ fontSize: r * 0.95, fontWeight: 700, fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
              {c.members.length}
            </text>
          </g>
        )
      })}
    </g>
  )
}

/** A state circle's number: exact under 1,000, else "1.3k" or "13k", so it fits the circle; the hover says it exactly (#3978). */
export function bubbleLabel(n: number): string {
  return n < 1000 ? String(n) : n < 9950 ? `${(n / 1000).toFixed(1)}k` : `${Math.round(n / 1000)}k`
}

/**
 * The national sites map (#2253): one circle per state, drawn like a drilled map's cluster circle (#2801), sized by its count with the count in white, like the Data
 * explorer's Bubbles view. `onEnter` / `onPick` take the state code, so hover and click act as on the state's shape.
 */
export function StateSiteBubbles({
  bubbles,
  unit,
  nameOf,
  onEnter,
  onPick,
}: {
  bubbles: readonly StateSiteBubble[]
  unit: number
  nameOf: (code: string) => string
  onEnter?: (code: string) => void
  onPick?: (code: string) => void
}) {
  const shadowId = 'site-state-bubble-shadow'
  return (
    <g data-sites-layer="" data-sites-by-state="">
      <defs>
        <filter id={shadowId} x="-50%" y="-50%" width="200%" height="200%">
          <feDropShadow dx="0" dy={unit * 0.15} stdDeviation={unit * 0.25} floodColor="#000000" floodOpacity="0.35" />
        </filter>
      </defs>
      {bubbles.map((b) => (
        <g key={b.code} data-mark="" data-site-state={b.code} data-site-count={b.n} style={{ cursor: onPick ? 'pointer' : undefined, transformOrigin: `${b.x}px ${b.y}px` }} onMouseEnter={onEnter ? () => onEnter(b.code) : undefined} onClick={onPick ? () => onPick(b.code) : undefined}>
          <circle cx={b.x} cy={b.y} r={b.r} fill={STATE_BUBBLE_FILL} stroke="#ffffff" strokeWidth={unit * 0.35} filter={`url(#${shadowId})`}>
            <title>{stateBubbleTitle(nameOf(b.code), b)}</title>
          </circle>
          <text x={b.x} y={b.y} textAnchor="middle" dominantBaseline="central" fill="#ffffff" pointerEvents="none" style={{ fontSize: Math.min(b.r * 0.95, unit * 2.2, (b.r * 1.7) / (0.52 * bubbleLabel(b.n).length)), fontWeight: 700, fontFamily: "'Source Sans 3', system-ui, sans-serif" }}>
            {bubbleLabel(b.n)}
          </text>
        </g>
      ))}
    </g>
  )
}

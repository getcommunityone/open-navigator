import { useMemo } from 'react'
import { CLUSTER_FILL, SITE_STYLE, clusterRadius, clusterSites, clusterTitle, siteTitle, type MapSite, type SiteStatus } from './siteMarkers'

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
export default function SiteMarks({ marks, unit, near }: { marks: readonly SiteMark[]; unit: number; near: number }) {
  const clusters = useMemo(() => clusterSites(marks, unit * near), [marks, unit, near])
  const shadowId = 'site-cluster-shadow'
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
          const st = SITE_STYLE[site.status]
          const h = unit * 0.9
          return (
            <path key={site.id} data-site={site.status} d={`M${x} ${y - h}L${x + h} ${y}L${x} ${y + h}L${x - h} ${y}Z`} fill={st.fill} stroke={st.stroke} strokeWidth={unit * 0.22} strokeLinejoin="round">
              <title>{siteTitle(site)}</title>
            </path>
          )
        }
        const r = clusterRadius(c.members.length, unit)
        return (
          <g key={c.members[0]!.site.id} data-site-cluster={c.members.length}>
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

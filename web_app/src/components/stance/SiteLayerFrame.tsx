import { lazy, Suspense, type ReactNode } from 'react'
import { useInRouterContext, useSearchParams } from 'react-router-dom'
import ChartFrame, { type LegendItem } from '../chart/ChartFrame'
import { CLUSTER_KEY, SITE_STYLE, siteCredit, type MapSite, type SiteStatus } from './siteMarkers'

const SiteStreetMap = lazy(() => import('./SiteStreetMap'))

const ORDER: SiteStatus[] = ['operating', 'under_construction', 'planned']

/** The street map's key (#2279): a round pin per status drawn, then the numbered bubble. */
export function streetSiteKey(sites: readonly MapSite[]): LegendItem[] {
  const rows: LegendItem[] = ORDER.flatMap((st) => {
    const n = sites.filter((s) => s.status === st).length
    if (n === 0) return []
    const style = SITE_STYLE[st]
    const outline = style.shape === 'diamond-outline'
    return [{ key: `site-${st}`, label: `Data center site, ${style.words} (${n})`, color: outline ? style.stroke : style.fill, shape: outline ? ('ring' as const) : ('dot' as const), className: outline ? undefined : 'folio-dot-ring' }]
  })
  return rows.length && sites.length > 1 ? [...rows, { ...CLUSTER_KEY, label: 'Number: sites close together; click or zoom in to see each one' }] : rows
}

type Props = { sites: readonly MapSite[]; scopeLabel: string; controls: ReactNode; note?: string | null }

/** `?site=` keeps the open pin in the URL, so Back, reload and a shared link land on it (#2279). */
function WithSiteParam(p: Props) {
  const [sp, setSp] = useSearchParams()
  const focus = sp.get('site')
  // Functional update: clustering closes and reopens a popup as it zooms, faster than a render, so read the latest URL.
  const onOpenSite = (id: string | null) =>
    setSp(
      (prev) => {
        if ((prev.get('site') ?? null) === id) return prev
        const next = new URLSearchParams(prev)
        if (id) next.set('site', id)
        else next.delete('site')
        return next
      },
      { replace: true, preventScrollReset: true },
    )
  return <Frame {...p} focusSiteId={focus} onOpenSite={onOpenSite} />
}

function Frame({ sites, scopeLabel, controls, note, focusSiteId = null, onOpenSite }: Props & { focusSiteId?: string | null; onOpenSite?: (id: string | null) => void }) {
  const credit = siteCredit(sites)
  return (
    <figure className="stance-map stance-map--sites" data-layer="sites">
      <ChartFrame
        title={`Data center sites · ${scopeLabel}`}
        caption="Operating, under construction and planned data centers from open inventories. Zoom in, or click a number, to see each site by name."
        legend={streetSiteKey(sites)}
        controls={controls}
        source={credit ? <span data-site-credit="">{credit}</span> : undefined}
      >
        <Suspense fallback={<div style={{ height: 'min(70vh, 560px)' }} role="status">Loading the map of data center sites…</div>}>
          <SiteStreetMap sites={sites} scopeLabel={scopeLabel} focusSiteId={focusSiteId} onOpenSite={onOpenSite} />
        </Suspense>
      </ChartFrame>
      {note && <p className="stance-note" data-layer-note="sites">{note}</p>}
    </figure>
  )
}

/**
 * The "Data center locations" layer of a state's data-centers map (#2279): a street map in the same frame as the comments
 * map (title, key, the Show switch), drilled in place: clicking a number zooms in, clicking a pin opens the site. It never
 * leaves the page; the story's own drill-down stays a link.
 */
export default function SiteLayerFrame(p: Props) {
  return useInRouterContext() ? <WithSiteParam {...p} /> : <Frame {...p} />
}

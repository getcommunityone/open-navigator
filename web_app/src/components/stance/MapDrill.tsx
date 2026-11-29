import { useCallback, useEffect, useRef, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, fetchTopo } from '../../lib/dotMatrix'
import { COUNTRY_FRAME, drillThen } from '../../utils/heroZoom'

interface Props {
  /** The state the story is scoped to (null: the whole country). */
  stateCode: string | null
  /**
   * The map. Call `drill(code, go)` instead of switching the scope directly: the map on screen zooms into the state (or out to
   * the country, for null), then `go` switches.
   */
  children: (drill: (stateCode: string | null, go: () => void) => void) => ReactNode
}

/**
 * The Overview map's drill (#1195, #1552), the Data Explorer's motion: picking a state zooms the national map straight into
 * that state, and United States zooms the state's map straight out to the country, on the map already on screen and at once
 * (about 0.4 s), then the scope switches and the next map draws. So it is quick however long the next map's data takes. It
 * never moves focus or announces anything. With reduced motion asked for, it switches at once.
 */
export default function MapDrill({ stateCode, children }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null)

  const drill = useCallback((code: string | null, go: () => void) => {
    const svg = wrapRef.current?.querySelector<SVGSVGElement>('svg[data-map]')
    drillThen(svg, code ? { selector: `rect[data-state="${code}"]` } : { to: COUNTRY_FRAME }, go)
  }, [])

  // The county shapes are fetched once the reader reaches for the national map, so the county map draws as soon as its counts
  // arrive.
  const queryClient = useQueryClient()
  const prefetchCounties = useCallback(() => {
    void queryClient.prefetchQuery({ queryKey: ['us-atlas-counties-albers'], queryFn: () => fetchTopo(COUNTIES_ALBERS_TOPO), staleTime: 1000 * 60 * 60 })
  }, [queryClient])
  useEffect(() => {
    const wrap = wrapRef.current
    if (!wrap || stateCode) return
    wrap.addEventListener('pointerenter', prefetchCounties)
    wrap.addEventListener('focusin', prefetchCounties)
    return () => {
      wrap.removeEventListener('pointerenter', prefetchCounties)
      wrap.removeEventListener('focusin', prefetchCounties)
    }
  }, [stateCode, prefetchCounties])

  return (
    <div ref={wrapRef} className="stance-map-morph">
      {children(drill)}
    </div>
  )
}

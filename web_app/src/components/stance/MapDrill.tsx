import { useCallback, useEffect, useRef, type ReactNode } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { COUNTIES_ALBERS_TOPO, fetchTopo } from '../../lib/dotMatrix'
import usePrefersReducedMotion from '../../hooks/usePrefersReducedMotion'
import { useMapZoom } from './useMapZoom'

interface Props {
  /** The state the story is scoped to (null: the whole country). */
  stateCode: string | null
  /** The town the story is scoped to, when one is asked (a town drill pushes in). */
  city?: string | null
  /** The map; `beforePick` is kept for the callers' API and does nothing now (the zoom reads the map's frame itself). */
  children: (beforePick: (stateCode: string | null) => void) => ReactNode
}

const noop = () => {}

/**
 * The Overview map's drill (#1195, #1552): the shared straight `viewBox` zoom (`useMapZoom`), the same one the home hero uses.
 * Picking a state zooms in from the country; United States zooms back out; a town pushes in. Opening the story from a home map
 * click plays the same zoom from the home map's frame. It never moves focus or announces anything. With reduced motion asked
 * for it does nothing.
 */
export default function MapDrill({ stateCode, city = null, children }: Props) {
  const wrapRef = useRef<HTMLDivElement>(null)
  const reduced = usePrefersReducedMotion()
  const getContainer = useCallback(() => wrapRef.current, [])
  useMapZoom(getContainer, { placeKey: `${stateCode ?? ''}|${stateCode ? (city ?? '') : ''}`, stateCode, reduced })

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
      {children(noop)}
    </div>
  )
}

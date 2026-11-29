import { useCallback } from 'react'
import { useMapZoom } from '../stance/useMapZoom'

const PANEL_MAP = '#home-story-panel .home-story-map'

/**
 * The home hero's place change (#1550, #1552): the shared map drill zoom (`useMapZoom`). National -> state zooms straight in,
 * state -> National zooms straight out, and any other change (state -> state, a city) crossfades.
 */
export function useHeroStateZoom(placeKey: string, stateCode: string | null, reduced: boolean): void {
  const getContainer = useCallback(() => document.querySelector(PANEL_MAP), [])
  useMapZoom(getContainer, { placeKey, stateCode, reduced, crossfade: true })
}

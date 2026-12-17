import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'
import { mapCounty, mapDrillState, withMapCounty, withMapState } from '../utils/mapDrill'
import { track } from '../lib/analytics'

/** The map's drill state from the URL and a setter (#2304). A push, not a replace, so Back steps back out. */
export function useMapDrill() {
  const [sp, setSp] = useSearchParams()
  const state = mapDrillState(sp)
  const open = useCallback(
    (code: string | null) => {
      track('map_drill', code ? { level: 'state', state_code: code } : { level: 'country' })
      setSp((prev) => withMapState(prev, code), { preventScrollReset: true })
    },
    [setSp],
  )
  return { state, open }
}

/**
 * The county opened on a state's map, from the URL, and its setter (#4254). The first county is a push, so Back closes it;
 * moving to another county replaces it, so Back never steps through every county looked at.
 */
export function useMapCounty(stateCode: string | null) {
  const [sp, setSp] = useSearchParams()
  const county = mapCounty(sp, stateCode)
  const open = useCallback(
    (geoid: string | null) => {
      if (geoid === county) return
      if (geoid && stateCode) track('map_drill', { level: 'county', state_code: stateCode })
      setSp((prev) => withMapCounty(prev, geoid), { preventScrollReset: true, replace: county != null && geoid != null })
    },
    [setSp, county, stateCode],
  )
  return { county, open }
}

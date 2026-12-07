import { useCallback } from 'react'
import { useSearchParams } from 'react-router-dom'
import { mapDrillState, withMapState } from '../utils/mapDrill'

/** The map's drill state from the URL and a setter (#2304). A push, not a replace, so Back steps back out. */
export function useMapDrill() {
  const [sp, setSp] = useSearchParams()
  const state = mapDrillState(sp)
  const open = useCallback(
    (code: string | null) => setSp((prev) => withMapState(prev, code), { preventScrollReset: true }),
    [setSp],
  )
  return { state, open }
}

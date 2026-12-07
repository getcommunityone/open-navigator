import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'

export type ScopeLevel = 'national' | 'state' | 'city'

export interface LabScope {
  level: ScopeLevel
  stateCode: string | null
  stateName: string | null
  city: string | null
  /** "Tuscaloosa, Alabama" / "Alabama" / "National". */
  label: string
  /** "Tuscaloosa" / "Alabama" / "the United States", for sentences. */
  place: string
}

export function scopeOf(stateCode: string | null | undefined, city: string | null | undefined): LabScope {
  const code = stateCode && STATE_CODE_TO_NAME[stateCode.toUpperCase()] ? stateCode.toUpperCase() : null
  const stateName = code ? STATE_CODE_TO_NAME[code]! : null
  const c = code && city?.trim() ? city.trim() : null
  if (!code) return { level: 'national', stateCode: null, stateName: null, city: null, label: 'National', place: 'the United States' }
  if (!c) return { level: 'state', stateCode: code, stateName, city: null, label: stateName!, place: stateName! }
  return { level: 'city', stateCode: code, stateName, city: c, label: `${c}, ${stateName}`, place: c }
}

/** The page's scope, read from `?state=&city=` (web_app/CLAUDE.md: the URL is the authority for label and data). */
export function useLabScope() {
  const [sp, setSp] = useSearchParams()
  const scope = useMemo(() => scopeOf(sp.get('state'), sp.get('city')), [sp])
  /** Set the place; `null` state is National. Other params (view, topic, metric…) are kept; county is dropped. */
  const setPlace = useCallback(
    (stateCode: string | null, city: string | null = null, extra: Record<string, string | null> = {}) => {
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          n.delete('county')
          if (stateCode) n.set('state', stateCode)
          else n.delete('state')
          if (stateCode && city) n.set('city', city)
          else n.delete('city')
          for (const [k, v] of Object.entries(extra)) {
            if (v == null) n.delete(k)
            else n.set(k, v)
          }
          return n
        },
        { preventScrollReset: true },
      )
    },
    [setSp],
  )
  const setParam = useCallback(
    (key: string, value: string | null, replace = false) =>
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          if (value == null) n.delete(key)
          else n.set(key, value)
          return n
        },
        { preventScrollReset: true, replace },
      ),
    [setSp],
  )
  return { scope, sp, setPlace, setParam }
}

/** The query string for a scope, for links that carry it (`?state=AL&city=Tuscaloosa`, or empty). */
export function scopeQuery(scope: Pick<LabScope, 'stateCode' | 'city'>, extra: Record<string, string> = {}): string {
  const n = new URLSearchParams()
  if (scope.stateCode) n.set('state', scope.stateCode)
  if (scope.stateCode && scope.city) n.set('city', scope.city)
  for (const [k, v] of Object.entries(extra)) n.set(k, v)
  const s = n.toString()
  return s ? `?${s}` : ''
}

// The place scope every openai concept reads from the URL (?state=AL&city=Tuscaloosa), and its one-click broadening.
import { useCallback, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'

export type ScopeLevel = 'national' | 'state' | 'city'

export interface Scope {
  level: ScopeLevel
  stateCode: string | null
  stateName: string | null
  city: string | null
}

export function makeScope(stateCode: string | null | undefined, city: string | null | undefined): Scope {
  const st = stateCode && STATE_CODE_TO_NAME[stateCode.toUpperCase()] ? stateCode.toUpperCase() : null
  const c = st && city?.trim() ? city.trim() : null
  return { level: c ? 'city' : st ? 'state' : 'national', stateCode: st, stateName: st ? STATE_CODE_TO_NAME[st]! : null, city: c }
}

/** "Tuscaloosa, AL", "Alabama" or "the United States". */
export function scopeName(s: Scope, nationalWord = 'the United States'): string {
  if (s.city) return `${s.city}, ${s.stateCode}`
  return s.stateName ?? nationalWord
}

/** The short label a section prints for the scope its figures were counted for. */
export function countedFor(s: Scope): string {
  if (s.city) return `Counted for ${s.city}, ${s.stateCode}`
  if (s.stateName) return `Counted for all of ${s.stateName}`
  return 'Counted nationally'
}

export const broader = (s: Scope): Scope => (s.city ? makeScope(s.stateCode, null) : makeScope(null, null))

export function scopeQuery(s: Scope, extra?: Record<string, string | null | undefined>): string {
  const p = new URLSearchParams()
  if (s.stateCode) p.set('state', s.stateCode)
  if (s.city) p.set('city', s.city)
  for (const [k, v] of Object.entries(extra ?? {})) if (v) p.set(k, v)
  const q = p.toString()
  return q ? `?${q}` : ''
}

/** The page's scope, and a setter that keeps every other URL parameter except the ones a new place invalidates. */
export function useLabScope() {
  const [sp, setSp] = useSearchParams()
  const stateParam = sp.get('state')
  const cityParam = sp.get('city')
  const scope = useMemo(() => makeScope(stateParam, cityParam), [stateParam, cityParam])
  const setScope = useCallback(
    (stateCode: string | null, city: string | null, extra?: Record<string, string | null>) =>
      setSp(
        (prev) => {
          const n = new URLSearchParams(prev)
          for (const k of ['state', 'city', 'county', 'proposition']) n.delete(k)
          if (stateCode) n.set('state', stateCode)
          if (stateCode && city) n.set('city', city)
          for (const [k, v] of Object.entries(extra ?? {})) {
            if (v) n.set(k, v)
            else n.delete(k)
          }
          return n
        },
        { preventScrollReset: true },
      ),
    [setSp],
  )
  return { scope, setScope, sp, setSp }
}

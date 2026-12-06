import { useSearchParams } from 'react-router-dom'
import { STATE_CODE_TO_NAME } from '../../../utils/stateMapping'

export type LabConcept = 'search' | 'map' | 'stories'

/** The place, topic and explorer choices carried in the URL (#2118). */
export function useLabPlace() {
  const [sp, setSp] = useSearchParams()
  const rawState = (sp.get('state') || '').trim().toUpperCase()
  const stateCode = rawState && STATE_CODE_TO_NAME[rawState] ? rawState : null
  const city = stateCode ? (sp.get('city') || '').trim() || null : null
  const county = stateCode ? (sp.get('county') || '').replace(/\D/g, '').padStart(5, '0') : null
  const countyGeoid = stateCode && sp.get('county') ? county : null
  const topic = sp.get('topic') || 'data-centers'
  const view = sp.get('view') === 'numbers' ? 'numbers' : 'decisions'
  const metric = sp.get('metric') || 'median_household_income'
  const year = (sp.get('year') || '').replace(/\D/g, '').slice(0, 4)
  const follow = sp.get('follow') || null
  const stateName = stateCode ? STATE_CODE_TO_NAME[stateCode]! : null
  const label = !stateCode ? 'National' : city ? `${city}, ${stateName}` : stateName!

  const patch = (updates: Record<string, string | null>) => {
    setSp(
      (prev) => {
        const next = new URLSearchParams(prev)
        for (const [key, value] of Object.entries(updates)) {
          if (value == null || value === '') next.delete(key)
          else next.set(key, value)
        }
        return next
      },
      { replace: true },
    )
  }

  const setPlace = (nextState: string | null, nextCity: string | null, extra?: { county?: string | null }) => {
    patch({
      state: nextState,
      city: nextState && nextCity ? nextCity : null,
      county: nextState ? extra?.county ?? null : null,
    })
  }

  const broaden = () => {
    if (city) patch({ city: null })
    else if (stateCode) patch({ state: null, city: null, county: null })
  }

  return {
    sp,
    setSp,
    stateCode,
    stateName,
    city,
    countyGeoid,
    topic,
    view,
    metric,
    year,
    follow,
    label,
    patch,
    setPlace,
    broaden,
  }
}

export type LabPlace = ReturnType<typeof useLabPlace>

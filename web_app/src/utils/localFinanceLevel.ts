/**
 * #4877: which single-level `/api/local-finance?level=…` calls can be answered for a place.
 *
 * The API needs a city for `level=city`, a county for `level=county`, and a city or county for
 * `level=school_district`; without them it answers 400. A county page (no city) used to ask for
 * the city level anyway, so every visit logged a failed request. A level this returns false for
 * is not requested, and the money modal treats it as "no data for this level".
 */
export type FinanceLevel = 'city' | 'county' | 'state' | 'school_district'

export function canFetchFinanceLevel(level: FinanceLevel, place: { city?: string | null; county?: string | null }): boolean {
  const has = (v?: string | null) => Boolean(v && v.trim())
  switch (level) {
    case 'state':
      return true
    case 'city':
      return has(place.city)
    case 'county':
      return has(place.county)
    case 'school_district':
      return has(place.city) || has(place.county)
  }
}

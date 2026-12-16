import api from '../lib/api'

/**
 * Free medicine from patient assistance programs (#2945): `GET /api/health/free-medicine` (`api/routes/free_medicine.py`).
 * Typed here by hand, mirroring the route's `FreeMedicine` / `FreeMedicineItem` models, because `lib/api.types.ts` is
 * generated from a running API (`npm run gen:api`).
 */
export interface FreeMedicineItem {
  grantor_ein: string
  grantor_name: string | null
  /** The drug company behind the program; null until a served table links it (never guessed from the name). */
  company_name: string | null
  /** A 4-digit year, as a string on the wire (CLAUDE.md "Calendar Years"). */
  tax_year: string
  /** Summed as filed: usually the value of the medicine at drug prices, not cash. */
  amount: number | null
  grant_lines: number
  source_url: string | null
}

export interface FreeMedicine {
  available: boolean
  as_of: string | null
  state_code: string | null
  tax_year: string | null
  attribution: string
  how_valued: string
  state_note: string | null
  items: FreeMedicineItem[]
}

export async function fetchFreeMedicine(stateCode?: string | null, limit = 100): Promise<FreeMedicine> {
  const params: Record<string, string | number> = { limit }
  if (stateCode) params.state = stateCode
  const res = await api.get<FreeMedicine>('/health/free-medicine', { params })
  return res.data
}

import { useQuery } from '@tanstack/react-query'
import api from '../lib/api'
import type { components } from '../lib/api.types'

/** Where a place allows short-term rentals, by area, as its own ordinance says (#3102). */
export type RuleArea = components['schemas']['RuleArea']
export type RulePlace = components['schemas']['RulePlace']
export type RuleAreas = components['schemas']['RuleAreas']

export async function fetchRuleAreas(stateCode: string): Promise<RuleAreas> {
  const res = await api.get<RuleAreas>('/short-term-rentals/rule-areas', { params: { state_code: stateCode } })
  return res.data
}

/** The drilled state's places whose rules have been read. Asked only on the short-term rentals topic. */
export function useRuleAreas(stateCode: string | null | undefined, enabled: boolean) {
  const on = enabled && Boolean(stateCode)
  const q = useQuery({ queryKey: ['rental-rule-areas', stateCode], queryFn: () => fetchRuleAreas(stateCode as string), enabled: on, staleTime: 30 * 60_000, retry: 1 })
  return { places: on ? (q.data?.places ?? []) : [], pending: on && q.isPending }
}

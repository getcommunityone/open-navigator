import { useQuery } from '@tanstack/react-query'
import { fetchCrashStates } from '../../api/deadlyCrashes'

/** Deadly crashes per state (#4022): one small answer that gives the title its count and a state's map its bounds. */
export function useCrashStates() {
  return useQuery({ queryKey: ['deadly-crashes', 'states'], queryFn: fetchCrashStates, staleTime: 30 * 60_000, retry: 1 })
}

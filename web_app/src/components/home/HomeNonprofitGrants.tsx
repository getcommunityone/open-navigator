import { useQuery } from '@tanstack/react-query'
import { fetchNonprofitWorkforceGrants } from '../../api/fundingGrants'
import NonprofitGrantsList from './NonprofitGrantsList'

/** Only the Jobs and workforce story shows this (#2835): the open grants a nonprofit can apply for. */
export default function HomeNonprofitGrants() {
  const q = useQuery({ queryKey: ['funding-grants', 'nonprofit', 'jobs-and-workforce'], queryFn: fetchNonprofitWorkforceGrants, staleTime: 10 * 60 * 1000 })
  return <NonprofitGrantsList data={q.data} isLoading={q.isLoading} isError={q.isError} />
}

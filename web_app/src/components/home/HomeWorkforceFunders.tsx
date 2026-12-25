import { useQuery } from '@tanstack/react-query'
import { fetchWorkforceFunders } from '../../api/fundingGrants'
import WorkforceFundersList from './WorkforceFundersList'

/** Only the Jobs and workforce story shows this (#2838), and only once a state is picked. */
export default function HomeWorkforceFunders({ stateCode, stateName }: { stateCode: string; stateName: string }) {
  const q = useQuery({ queryKey: ['funding-funders', 'jobs-and-workforce', stateCode], queryFn: () => fetchWorkforceFunders(stateCode), staleTime: 10 * 60 * 1000 })
  return <WorkforceFundersList stateName={stateName} data={q.data} isLoading={q.isLoading} isError={q.isError} />
}

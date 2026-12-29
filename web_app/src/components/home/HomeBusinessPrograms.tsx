import { useQuery } from '@tanstack/react-query'
import { fetchBusinessPrograms } from '../../api/fundingGrants'
import BusinessProgramsList from './BusinessProgramsList'

/** Only the Jobs and workforce story shows this (#2836): official government programs that help businesses. */
export default function HomeBusinessPrograms({ stateCode, stateName }: { stateCode?: string | null; stateName?: string | null }) {
  const q = useQuery({
    queryKey: ['funding-business-programs', stateCode ?? ''],
    queryFn: () => fetchBusinessPrograms(stateCode),
    staleTime: 10 * 60 * 1000,
  })
  return <BusinessProgramsList stateName={stateName} data={q.data} isLoading={q.isLoading} isError={q.isError} />
}

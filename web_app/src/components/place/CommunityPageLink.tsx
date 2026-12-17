import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import type { CommunitySite } from '../../lib/communitySites'

/** The way to the free page we host for a place with no website of its own (#2754). Nothing is drawn for a place that has one. */
export function CommunityPageLine({ jurisdictionId, placeName, eligible }: { jurisdictionId: string; placeName: string; eligible: boolean }) {
  if (!eligible) return null
  return (
    <p className="mt-4 text-gray-700" data-testid="community-page-link">
      We have no website on record for {placeName}.{' '}
      <Link to={`/community/${encodeURIComponent(jurisdictionId)}`} className="inline-block py-2 font-semibold text-teal-800 underline">
        See the free page we made for it
      </Link>
    </p>
  )
}

/**
 * #4255: the API decides which places get a page (`eligible`), so a place with a website, or one whose page was taken down,
 * shows no link; nor does a failed request.
 */
export default function CommunityPageLink({ jurisdictionId, placeName }: { jurisdictionId: string; placeName: string }) {
  const site = useQuery({
    queryKey: ['community-site', 'eligible', jurisdictionId],
    queryFn: async () => (await api.get<CommunitySite>(`/community-sites/${encodeURIComponent(jurisdictionId)}`)).data.eligible === true,
    staleTime: 60 * 60_000,
    retry: 0,
  })
  return <CommunityPageLine jurisdictionId={jurisdictionId} placeName={placeName} eligible={site.data === true} />
}

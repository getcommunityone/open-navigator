import { useQuery } from '@tanstack/react-query'
import { safeUrl } from '../../api/homelessResources'
import { fetchJobCentersNear, type JobsNearPlace } from '../../api/jobResources'
import { milesLabel } from '../../utils/bookHealth'
import { asOfDate } from '../../utils/helpScripts'
import { telHref } from '../../utils/officialScripts'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { useSitePlace } from './TopicSiteTown'

const LINK = 'font-semibold text-teal-800 underline underline-offset-2'

/** The centers near a town, nearest first. Without its data fetching, so a test can read it. */
export function JobCentersView({ d, placeName }: { d: JobsNearPlace; placeName: string }) {
  const jobs = d.jobs ?? []
  if (!d.available) return <p className="mt-6 text-base text-gray-700">No data available on job centers yet. Call 211 to find one.</p>
  if (jobs.length === 0) return <p className="mt-6 text-base text-gray-700">We have no job center on record near {placeName}. Call 211 to find one.</p>
  const source = safeUrl(jobs[0].source_url)
  const updated = asOfDate(jobs[0].source_updated_at)
  return (
    <>
      <h2 className="mt-8 text-xl font-bold text-gray-900">Job centers nearest {placeName}</h2>
      <ul className="mt-3 divide-y divide-gray-200 border-y border-gray-200" data-testid="topic-site-job-centers">
        {jobs.map((j) => {
          const miles = milesLabel(j.distance_miles ?? null)
          const tel = telHref(j.phone ?? null)
          const web = safeUrl(j.website_url ?? null)
          return (
            <li key={j.resource_id} className="py-4">
              <p className="text-lg font-semibold text-gray-900">{j.name}</p>
              <p className="mt-0.5 text-base text-gray-700">{[j.address || [j.city, j.state_code].filter(Boolean).join(', '), miles ? `about ${miles} away` : null].filter(Boolean).join(' · ')}</p>
              <p className="mt-1 flex flex-wrap gap-x-6 gap-y-1 text-base">
                {tel && <a href={tel} className={LINK}>{j.phone}</a>}
                {web && <a href={web} target="_blank" rel="noopener noreferrer" className={LINK}>Website</a>}
              </p>
            </li>
          )
        })}
      </ul>
      <p className="mt-3 text-sm text-gray-600">
        From {source ? <a href={source} className={LINK}>{jobs[0].source}</a> : jobs[0].source}{updated ? `, updated ${updated}` : ''}. Distances are from the middle of town. Call before you go.
      </p>
    </>
  )
}

/** Job services (#5267): what a job center does, then the ones nearest the town. */
export default function TopicSiteJobCenters({ stateCode, city }: { stateCode: string; city: string }) {
  const placeQ = useSitePlace(stateCode, city)
  const id = placeQ.data?.jurisdiction_id
  const q = useQuery({ queryKey: ['job-resources', 'near', id], queryFn: () => fetchJobCentersNear(id!), enabled: Boolean(id), staleTime: 30 * 60_000, retry: 1 })
  const failed = placeQ.isError ? placeQ : q.isError ? q : null
  const unknown = placeQ.isSuccess && !placeQ.data
  return (
    <div className="mt-8" data-testid="topic-site-job-services">
      <p className="text-base text-gray-800">American Job Centers are free. They can help with a job search, a résumé, training and unemployment questions.</p>
      {failed && <div className="mt-6"><LoadError what="the job centers" onRetry={() => void failed.refetch()} /></div>}
      {unknown && <p className="mt-6 text-base text-gray-700">We have no page for {city}. Try another town.</p>}
      {!failed && !unknown && !q.data && <div className="mt-6"><PanelSkeleton what="the job centers" minHeight={240} /></div>}
      {q.data && placeQ.data && <JobCentersView d={q.data} placeName={placeQ.data.name} />}
    </div>
  )
}

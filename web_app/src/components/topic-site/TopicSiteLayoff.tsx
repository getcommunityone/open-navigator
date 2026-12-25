import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { safeUrl } from '../../api/homelessResources'
import { fetchUnemploymentHelp, type StateUnemploymentHelp } from '../../api/jobResources'
import { siteHref, type TopicSite } from '../../topicSites/topicSites'
import { asOfDate } from '../../utils/helpScripts'
import { telHref } from '../../utils/officialScripts'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { StateLinks } from './TopicSiteState'

const LINK = 'font-semibold text-teal-800 underline underline-offset-2'
const FINDER = 'https://www.careeronestop.org/LocalHelp/UnemploymentBenefits/find-unemployment-benefits.aspx'

/** Where the state takes claims, or that we hold no link for it. Never a guessed link or number. */
export function ClaimHelp({ d, stateCode, stateName }: { d: StateUnemploymentHelp | null; stateCode: string; stateName: string }) {
  if (!d) {
    return (
      <p className="mt-2 text-base text-gray-700">
        We have no claim link for {stateName} yet. <a href={`${FINDER}?location=${stateCode}`} target="_blank" rel="noopener noreferrer" className={LINK}>Find it on CareerOneStop</a>, from the U.S. Department of Labor.
      </p>
    )
  }
  const site = safeUrl(d.claim_url ?? null)
  const info = safeUrl(d.info_url ?? null)
  const source = safeUrl(d.source_url ?? null)
  const tel = telHref(d.claim_phone ?? null)
  const updated = asOfDate(d.source_updated_at)
  return (
    <>
      <p className="mt-2 text-base text-gray-800">File in the state where you worked. Most states take claims online or by phone.</p>
      <p className="mt-3 flex flex-wrap items-center gap-x-6 gap-y-2 text-base">
        {site && <a href={site} target="_blank" rel="noopener noreferrer" className="inline-flex min-h-[44px] items-center rounded-lg bg-[#0f766e] px-4 font-semibold text-white hover:bg-[#115e59]">File in {stateName}</a>}
        {d.claim_phone && (tel ? <a href={tel} className={LINK}>{d.claim_phone}</a> : <span>{d.claim_phone}</span>)}
        {info && <a href={info} target="_blank" rel="noopener noreferrer" className={LINK}>How it works in {stateName}</a>}
      </p>
      <p className="mt-3 text-sm text-gray-600">
        From {source ? <a href={source} className={LINK}>CareerOneStop</a> : 'CareerOneStop'}, U.S. Department of Labor{updated ? `, updated ${updated}` : ''}.
      </p>
    </>
  )
}

/** After a layoff (#5267): the state's unemployment claim, then a person who can help. */
export default function TopicSiteLayoff({ site, sectionId, stateCode }: { site: TopicSite; sectionId: string; stateCode: string | null | undefined }) {
  const q = useQuery({ queryKey: ['jobs', 'unemployment-help', stateCode], queryFn: () => fetchUnemploymentHelp(stateCode!), enabled: Boolean(stateCode), staleTime: 60 * 60_000, retry: 1 })
  const stateName = stateCode ? (STATE_CODE_TO_NAME[stateCode] ?? stateCode) : null
  return (
    <div className="mt-8" data-testid="topic-site-layoff">
      <h2 className="text-xl font-bold text-gray-900">File for unemployment</h2>
      {!stateCode && <p className="mt-2 text-base text-gray-800">Each state takes its own claims. Choose the state you worked in below.</p>}
      {stateCode && q.isPending && <PanelSkeleton what="the claim link" minHeight={120} />}
      {q.isError && <LoadError what="the claim link" onRetry={() => void q.refetch()} />}
      {stateCode && q.isSuccess && <ClaimHelp d={q.data} stateCode={stateCode} stateName={stateName!} />}
      <h2 className="mt-8 text-xl font-bold text-gray-900">Talk to a person</h2>
      <p className="mt-2 text-base text-gray-800">
        A job center is free, and can help with a claim, training and a job search. <Link to={siteHref(site.slug, 'services', { stateCode })} className={LINK}>Find one near you</Link>.
        For help with food or rent, <a href="tel:211" className={LINK}>call 211</a>.
      </p>
      <StateLinks site={site} section={sectionId} except={stateCode} />
    </div>
  )
}

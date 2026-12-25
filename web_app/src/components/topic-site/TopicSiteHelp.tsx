import { useQuery } from '@tanstack/react-query'
import { fetchContinuumOfCare, fetchHelpResources, safeUrl, type HelpTag, type PlaceContinuumOfCare } from '../../api/homelessResources'
import { GetHelpView } from '../place/GetHelpHere'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import { useSitePlace } from './TopicSiteTown'

const LINK = 'font-semibold text-teal-800 underline underline-offset-2'

const FIRST: Partial<Record<HelpTag, string>> = {
  shelter: 'Need a place to stay tonight?',
  food_pantry: 'Need food today?',
  transitional_housing: 'Need help with housing?',
}

/** The way to a person, before any list: 211 knows what is open now, and we don't. */
export function CallFirst({ tag }: { tag: HelpTag }) {
  return (
    <div className="mt-8 rounded-xl border border-teal-700 bg-white p-5" data-testid="topic-site-211">
      <p className="text-xl font-bold text-gray-900">{FIRST[tag] ?? 'Need help?'} Call 211.</p>
      <p className="mt-1 text-base text-gray-800">
        In most places it is free and open day and night. You can also look on{' '}
        <a href="https://www.211.org" target="_blank" rel="noopener noreferrer" className={LINK}>211.org</a>. In an emergency, call 911.
      </p>
      <p className="mt-3 flex flex-wrap gap-3">
        <a href="tel:211" className="inline-flex min-h-[44px] items-center rounded-lg bg-[#0f766e] px-4 text-base font-semibold text-white hover:bg-[#115e59]">Call 211</a>
      </p>
      <p className="mt-3 text-sm text-gray-600">{tag === 'shelter' ? 'We don’t know which shelters have room. ' : ''}Call a place before you go: hours and rules change.</p>
    </div>
  )
}

/** HUD's referral contact for the place's own homelessness office, with the year of the list it is from. */
export function LocalOffice({ d }: { d: PlaceContinuumOfCare | undefined }) {
  const c = d?.available ? d.continuum_of_care : null
  if (!c || (!c.contact_phone && !c.contact_email)) return null
  const source = safeUrl(c.source_url)
  const phone = c.contact_phone ? `${c.contact_phone}${c.contact_phone_ext ? ` ext. ${c.contact_phone_ext}` : ''}` : null
  return (
    <section className="mt-8 rounded-xl border border-gray-200 bg-white p-5" aria-label="The local office for homelessness help" data-testid="topic-site-office">
      <h2 className="text-xl font-bold text-gray-900">The local office for homelessness help</h2>
      <p className="mt-1 text-base text-gray-800">{c.coc_name} plans homelessness help for this area and can tell you how to ask for housing.</p>
      <p className="mt-3 flex flex-wrap gap-x-6 gap-y-2 text-base">
        {phone && <a href={`tel:${c.contact_phone!.replace(/[^+\d]/g, '')}`} className={LINK}>{phone}</a>}
        {c.contact_email && <a href={`mailto:${c.contact_email}`} className={LINK}>{c.contact_email}</a>}
      </p>
      <p className="mt-3 text-sm text-gray-600">
        From {source ? <a href={source} className={LINK}>HUD’s list of contacts</a> : 'HUD’s list of contacts'}{c.contact_year ? `, ${c.contact_year}` : ''}. It may have changed since.
      </p>
    </section>
  )
}

function Listings({ tag, jurisdictionId, placeName }: { tag: HelpTag; jurisdictionId: string; placeName: string }) {
  // The town page's own query, so the two lists are one answer.
  const q = useQuery({ queryKey: ['homeless-resources', jurisdictionId, tag], queryFn: () => fetchHelpResources(jurisdictionId, tag), staleTime: 10 * 60_000, retry: 1 })
  const housing = tag === 'transitional_housing'
  const officeQ = useQuery({ queryKey: ['continuum-of-care', jurisdictionId], queryFn: () => fetchContinuumOfCare(jurisdictionId), staleTime: 60 * 60_000, retry: 1, enabled: housing })
  return (
    <>
      {housing && <LocalOffice d={officeQ.data} />}
      <div className="mt-8">
        <GetHelpView placeName={placeName} tag={tag} data={q.data} loading={q.isPending} failed={q.isError} />
      </div>
    </>
  )
}

/** One kind of help in a town (#5262): 211 first, then the listings the town page shows. A withheld address stays withheld. */
export default function TopicSiteHelp({ tag, stateCode, city }: { tag: HelpTag; stateCode: string | null | undefined; city: string | null | undefined }) {
  const q = useSitePlace(stateCode, city)
  const asked = Boolean(stateCode && city)
  return (
    <div data-testid="topic-site-help">
      <CallFirst tag={tag} />
      {asked && q.isPending && <PanelSkeleton what={city!} minHeight={240} />}
      {asked && q.isError && <LoadError what={city!} onRetry={() => void q.refetch()} />}
      {asked && q.isSuccess && !q.data && <p className="mt-8 text-base text-gray-700">We have no page for {city}. Try another town.</p>}
      {q.data && <Listings tag={tag} jurisdictionId={q.data.jurisdiction_id} placeName={q.data.name} />}
    </div>
  )
}

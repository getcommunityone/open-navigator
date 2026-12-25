import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { EMERGENCY_NOTICE, NOT_MEDICAL_ADVICE } from '../../api/careLinks'
import { siteHref, type TopicSite } from '../../topicSites/topicSites'
import BookHealthAppointment from '../actions/BookHealthAppointment'
import LoadError from '../loading/LoadError'
import PanelSkeleton from '../loading/PanelSkeleton'
import CareLinks from '../place/CareLinks'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import FreeMedicinePanel from '../stance/FreeMedicinePanel'
import { StateLinks } from './TopicSiteState'
import { useSitePlace } from './TopicSiteTown'

const LINK = 'font-semibold text-teal-800 underline underline-offset-2'
const STORY = 'folio stance-game stance-story topic-story topic-site-panels'

/** The 911 line first and the advice line last, on every page that sends a reader to care. */
function CarePage({ children, id }: { children: ReactNode; id: string }) {
  return (
    <div className="mt-8" data-testid={id}>
      <p className="font-semibold text-red-800" role="note">{EMERGENCY_NOTICE}</p>
      {children}
      <p className="mt-6 text-sm text-gray-600">This isn’t medical advice.</p>
    </div>
  )
}

/** Other ways to get care: the story's own search for the health centers nearest a ZIP code, which we never keep. */
export function TopicSiteCareNear() {
  return (
    <CarePage id="topic-site-care-near">
      <p className="mt-4 text-base text-gray-800">Community health centers see people with or without insurance. Many offer dental and mental health care too, so ask when you call.</p>
      <div className={`topic-site-after ${STORY}`} data-mode="stacked" style={HOUSE_STYLE}>
        <BookHealthAppointment />
      </div>
      <p className="mt-6 text-base text-gray-800">
        Not sure where to start? <a href="tel:211" className={LINK}>Call 211</a>. In a mental health crisis, <a href="tel:988" className={LINK}>call or text 988</a>.
      </p>
    </CarePage>
  )
}

/** Paying for care: what a health center charges, then the free medicine programs on record for the state or the country. */
export function TopicSiteCarePaying({ site, sectionId, stateCode }: { site: TopicSite; sectionId: string; stateCode: string | null | undefined }) {
  return (
    <CarePage id="topic-site-care-paying">
      <h2 className="mt-6 text-xl font-bold text-gray-900">Clinics that charge what you can pay</h2>
      <p className="mt-1 text-base text-gray-800">
        Federally funded health centers set their fees by your income and family size. Ask for the “sliding fee” when you call.{' '}
        <Link to={siteHref(site.slug, 'care', { stateCode })} className={LINK}>Find one near you</Link>
      </p>
      <div className={`topic-site-after ${STORY}`} data-mode="stacked" style={HOUSE_STYLE}>
        <FreeMedicinePanel stateCode={stateCode} />
      </div>
      <StateLinks site={site} section={sectionId} except={stateCode} />
    </CarePage>
  )
}

/** Before you go: the hand-checked links a town's hospitals and clinics post to check a wait or book a visit. */
export function TopicSiteCareBefore({ stateCode, city }: { stateCode: string | null | undefined; city: string | null | undefined }) {
  const q = useSitePlace(stateCode, city)
  if (!stateCode || !city) return <p className="mt-8 font-semibold text-red-800" role="note">{EMERGENCY_NOTICE}</p>
  return (
    <div className="mt-8" data-testid="topic-site-care-before">
      {/* CareLinks opens with the 911 line itself. */}
      {q.data ? <CareLinks jurisdictionId={q.data.jurisdiction_id} placeName={q.data.name} /> : <p className="font-semibold text-red-800" role="note">{EMERGENCY_NOTICE}</p>}
      {q.isPending && <PanelSkeleton what={city} minHeight={240} />}
      {q.isError && <LoadError what={city} onRetry={() => void q.refetch()} />}
      {q.isSuccess && !q.data && <p className="mt-4 text-base text-gray-700">We have no page for {city}. Try another town.</p>}
      <h2 className="mt-8 text-xl font-bold text-gray-900">Call first and ask</h2>
      <ul className="mt-2 list-disc space-y-1 pl-5 text-base text-gray-800">
        <li>Are you taking new patients, and what are your hours?</li>
        <li>What will it cost, with or without insurance?</li>
        <li>What should I bring?</li>
      </ul>
      {!q.data && <p className="mt-6 text-sm text-gray-600">{NOT_MEDICAL_ADVICE}</p>}
    </div>
  )
}

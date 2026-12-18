import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import { fetchDonationConfig, type DonationConfig } from '../../api/donations'
import { fetchPlace } from '../../api/places'
import { gaClientId, track } from '../../lib/analytics'
import { actionClicked, isControl, useActionShown } from '../../lib/actionReach'
import { fetchOfficialContacts } from '../../api/officialContacts'
import { everyOrgDonateUrl, newPartnerDonationId } from '../../utils/donateLink'
import FollowTargetButton from '../FollowTargetButton'
import NewsletterSignup from '../NewsletterSignup'
import MeetingActions from './MeetingActions'
import OfficialActions from './OfficialActions'
import {
  FIND_LEGISLATOR_URL,
  GENERAL_SUBJECT,
  hasAnyAction,
  placeToLookUp,
  primaryAction,
  primaryLabel,
  recordActionPlan,
  withContacts,
  withGiving,
  withPlace,
  type ActionType,
  type RecordActionInput,
  type RecordActionPlan,
  type RecordKind,
} from './recordActionPlan'

export const RECORD_ACTIONS_ID = 'record-actions'
const PHONE = '(max-width: 767px)'

/** Filled: the page has one of these, its main action. */
export const MAIN_BUTTON = 'inline-flex min-h-[44px] items-center rounded-lg bg-[#354F52] px-4 py-2 text-sm font-semibold text-white hover:bg-[#2b4043]'

/** Tells one record from the next on the same page, so each counts as seen once. It stays in the page. */
const recordKeyOf = (p: RecordActionInput) => [p.kind, p.jurisdictionId, p.placeName, p.topic?.slug, p.ein, p.causeName, p.meeting?.url].join('|')

/**
 * "What you can do" on a record page (#4210, #4252): one main action, then the others the record has, at most two. The main
 * one is picked by `primaryAction`: add an upcoming meeting to a calendar, contact a leader, give to a nonprofit, or follow.
 * Everything shown comes from the record's own fields, so a record without the field simply has no such action, and a record
 * with none shows nothing at all, not even the heading.
 *
 * On a phone the main action is also in a bar at the bottom of the screen until the reader reaches the block (`bar`).
 * Only one `RecordActions` with a bar belongs on a page. The controls load their data once the block is near the screen, or
 * straight away on a phone, where the bar must name an action that really works.
 */
export default function RecordActions({ bar = true, heading = 'What you can do', ...props }: RecordActionInput & { bar?: boolean; heading?: string }) {
  const full = recordActionPlan(props)
  // Giving is the only thing an organization page offers, so ask whether it is switched on first: otherwise the heading
  // would show with nothing under it.
  const giving = useQuery({ queryKey: ['donations', 'config'], queryFn: fetchDonationConfig, staleTime: 60 * 60_000, retry: 0, enabled: Boolean(full.donate) })
  const ref = useRef<HTMLElement | null>(null)
  const [near, setNear] = useState(false)
  const [phone, setPhone] = useState(false)
  // Below: the block is still further down the page. Only then does the bar show.
  const [below, setBelow] = useState(false)
  const load = near || (bar && phone)
  // A decision or meeting names its city but not its place id, so ask for it.
  const lookup = placeToLookUp(full)
  const found = useQuery({
    queryKey: ['place', 'by-name', lookup?.state, lookup?.city],
    queryFn: () => fetchPlace(lookup as { state: string; city: string }),
    staleTime: 60 * 60_000,
    retry: 0,
    enabled: load && Boolean(lookup),
  })
  // The same query OfficialActions makes, so it is asked once.
  const contacts = useQuery({
    queryKey: ['officials', 'contacts', full.officials?.stateCode, full.officials?.city],
    queryFn: () => fetchOfficialContacts(full.officials!.stateCode, full.officials!.city),
    staleTime: 30 * 60_000,
    retry: 1,
    enabled: load && Boolean(full.officials),
  })
  const c = contacts.data
  const anyContact = c ? Boolean((c.available && c.officials.length > 0) || c.office_contact?.phone || c.office_contact?.email) : undefined
  const plan = withContacts(withPlace(withGiving(full, giving.data), found.data, props.jurisdictionType), anyContact)
  const any = hasAnyAction(plan)

  useEffect(() => {
    if (typeof window.matchMedia !== 'function') return
    const mq = window.matchMedia(PHONE)
    const set = () => setPhone(mq.matches)
    set()
    mq.addEventListener?.('change', set)
    return () => mq.removeEventListener?.('change', set)
  }, [])

  useEffect(() => {
    const el = ref.current
    if (!el) return
    if (typeof IntersectionObserver === 'undefined') {
      setNear(true)
      return
    }
    const nearIo = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setNear(true)
          nearIo.disconnect()
        }
      },
      { rootMargin: '400px' },
    )
    const seenIo = new IntersectionObserver((entries) => {
      const e = entries[entries.length - 1]
      if (e) setBelow(!e.isIntersecting && e.boundingClientRect.top > 0)
      // The bar covers the bottom of the screen, so the block counts as reached only once its button clears the bar.
    }, { rootMargin: '0px 0px -120px 0px' })
    nearIo.observe(el)
    seenIo.observe(el)
    return () => {
      nearIo.disconnect()
      seenIo.disconnect()
    }
  }, [any])

  const go = () => {
    setNear(true)
    const still = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
    ref.current?.scrollIntoView({ behavior: still ? 'auto' : 'smooth', block: 'start' })
    ref.current?.focus({ preventScroll: true })
  }

  const ready = near && (!plan.officials || contacts.isFetched)
  useActionShown(ref, { recordType: props.kind, actionType: ready ? primaryAction(plan) : null, recordKey: recordKeyOf(props) })

  if (!any) return null
  // While the officials are still being looked up the bar waits: it never names an action that may not be there.
  const settled = !plan.officials || (contacts.isFetched && anyContact !== false)
  return (
    <>
      <section
        ref={ref}
        id={bar ? RECORD_ACTIONS_ID : undefined}
        tabIndex={-1}
        aria-label={heading}
        className="mt-6 scroll-mt-24 rounded-lg border border-gray-200 bg-white p-5 text-left focus:outline-none"
        data-testid="record-actions"
      >
        <h2 className="text-lg font-bold text-gray-900">{heading}</h2>
        {near ? <RecordActionsView plan={plan} donationConfig={giving.data} recordType={props.kind} /> : <div className="mt-3 min-h-[44px]" aria-hidden="true" />}
      </section>
      {bar && phone && below && settled && <RecordActionBar plan={plan} donationConfig={giving.data} onGo={go} recordType={props.kind} recordKey={recordKeyOf(props)} />}
    </>
  )
}

/**
 * The main action at the bottom of a phone's screen (#4252). A link goes straight to its page; the others bring the reader
 * to the block, where the choices are. It leaves the lower right corner free for the page's own Close button, and sits on
 * top of a bottom menu when the page has one (`--phone-nav-height`).
 */
export function RecordActionBar({ plan, donationConfig, onGo, recordType, recordKey = '' }: {
  plan: RecordActionPlan
  donationConfig?: DonationConfig
  onGo: () => void
  recordType: RecordKind
  recordKey?: string
}) {
  const ref = useRef<HTMLDivElement | null>(null)
  const label = primaryLabel(plan)
  const main = primaryAction(plan)
  useActionShown(ref, { recordType, actionType: main, recordKey, where: 'bar' })
  if (!label || !main) return null
  return (
    <div
      ref={ref}
      onClickCapture={(e) => isControl(e.target) && actionClicked(recordType, main, 'bar')}
      className="fixed inset-x-0 z-30 border-t border-gray-200 bg-white py-3 pl-4 pr-20 shadow-[0_-2px_8px_rgba(0,0,0,0.08)] md:hidden"
      style={{ bottom: 'var(--phone-nav-height, 0px)', paddingBottom: 'max(0.75rem, env(safe-area-inset-bottom))' }}
      data-testid="record-actions-bar"
    >
      {main === 'donate' && plan.donate ? (
        <DonateLinkView nonprofit={plan.donate} config={donationConfig} note={false} />
      ) : main === 'legislator' ? (
        <LegislatorLink />
      ) : main === 'nonprofits' && plan.nonprofits ? (
        <Link to={plan.nonprofits.href} className={BAR_BUTTON}>{label}</Link>
      ) : (
        <button type="button" onClick={onGo} className={BAR_BUTTON}>{label}</button>
      )}
    </div>
  )
}
const BAR_BUTTON = `${MAIN_BUTTON} w-full justify-center`

function LegislatorLink() {
  return (
    <a href={FIND_LEGISLATOR_URL} target="_blank" rel="noopener noreferrer" className={MAIN_BUTTON}>
      Find your state legislators ↗
    </a>
  )
}

/** The controls themselves (what the tests render): the main action first, the only filled one, the others after it. */
export function RecordActionsView({ plan, donationConfig, recordType }: { plan: RecordActionPlan; donationConfig?: DonationConfig; recordType: RecordKind }) {
  const main = primaryAction(plan)
  // Each action's wrapper counts the presses inside it, so the reused controls need no change.
  const counts = (type: ActionType) => ({ onClickCapture: (e: React.MouseEvent) => void (isControl(e.target) && actionClicked(recordType, type)) })
  return (
    <div className="mt-3 space-y-4 [&_*]:max-w-full" data-main-action={main ?? undefined}>
      {plan.calendar && (
        <div data-testid="record-actions-calendar" {...counts('calendar')}>
          <MeetingActions item={plan.calendar} topic="" subject="" lead />
        </div>
      )}
      {plan.officials && (
        <div data-testid="record-actions-officials" {...counts('officials')}>
          <p className="mb-1 text-sm font-semibold text-gray-800">Contact your officials in {plan.officials.city}</p>
          {/* No curated topic on this record: the empty topic is dropped from the analytics event, and the draft reads
              "about local government decisions". */}
          <OfficialActions topic="" stateCode={plan.officials.stateCode} city={plan.officials.city} subject={GENERAL_SUBJECT} lead={main === 'officials'} />
        </div>
      )}
      {plan.legislator && (
        <div data-testid="record-actions-legislator" {...counts('legislator')}>
          <LegislatorLink />
          <p className="mt-1 text-sm text-gray-600">Your state legislators write and vote on state law. Opens Plural, where you find yours by address.</p>
        </div>
      )}
      {plan.donate && <div {...counts('donate')}><DonateLinkView nonprofit={plan.donate} config={donationConfig} /></div>}
      {plan.nonprofits && (
        <div data-testid="record-actions-nonprofits" {...counts('nonprofits')}>
          <Link to={plan.nonprofits.href} className={MAIN_BUTTON}>Find {plan.nonprofits.cause} nonprofits</Link>
          <p className="mt-1 text-sm text-gray-600">Searches our records for the name. Each nonprofit&apos;s page says how to give.</p>
        </div>
      )}
      {plan.topic && (
        <div data-testid="record-actions-topic" {...counts('topic')}>
          <FollowTargetButton targetType="topic" targetId={plan.topic.slug} name={plan.topic.name} showCount={false} quiet={main !== 'topic'} />
        </div>
      )}
      {plan.place && (
        <div data-testid="record-actions-place" {...counts('place')}>
          {/* #4251: an address box for a signed-out reader, the one-press follow for a signed-in one. */}
          {main !== 'place' && <p className="mb-1 text-sm font-semibold text-gray-800">Get {plan.place.name}&apos;s week by email</p>}
          <NewsletterSignup jurisdictionId={plan.place.id} placeName={plan.place.name} quiet={main !== 'place'} />
        </div>
      )}
    </div>
  )
}

/** A link to give to the nonprofit through Every.org; hidden while donations are not turned on (the Give line's switch). */
export function DonateLinkView({ nonprofit, config, note = true }: { nonprofit: NonNullable<RecordActionPlan['donate']>; config: DonationConfig | undefined; note?: boolean }) {
  if (!config?.enabled || !config.communityone_slug) return null
  const onClick = (e: React.MouseEvent<HTMLAnchorElement>) => {
    const url = everyOrgDonateUrl({
      identifier: nonprofit.ein,
      action: 'organization_page',
      topic: 'nonprofit',
      stateCode: nonprofit.stateCode,
      recipient: 'nonprofit',
      webhookToken: config.webhook_token ?? null,
      gaClientId: gaClientId(),
      partnerDonationId: newPartnerDonationId(),
    })
    if (!url) {
      e.preventDefault()
      return
    }
    e.currentTarget.href = url
    track('donate_start', { content_type: 'organization_page', method: 'nonprofit', topic: 'nonprofit', state_code: nonprofit.stateCode ?? undefined })
  }
  return (
    <div data-testid="record-actions-donate">
      <a
        href={`https://www.every.org/${nonprofit.ein}#donate`}
        target="_blank"
        rel="noopener noreferrer"
        onClick={onClick}
        data-give="nonprofit"
        className={MAIN_BUTTON}
      >
        Give to {nonprofit.name} ↗
      </a>
      {note && <p className="mt-1 text-sm text-gray-600">Opens Every.org, which handles the payment. We never see your card.</p>}
    </div>
  )
}

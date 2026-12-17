import { useEffect, useRef, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchDonationConfig, type DonationConfig } from '../../api/donations'
import { fetchPlace } from '../../api/places'
import { gaClientId, track } from '../../lib/analytics'
import { everyOrgDonateUrl, newPartnerDonationId } from '../../utils/donateLink'
import FollowTargetButton from '../FollowTargetButton'
import OfficialActions from './OfficialActions'
import {
  GENERAL_SUBJECT,
  hasAnyAction,
  placeToLookUp,
  recordActionPlan,
  withGiving,
  withPlace,
  type RecordActionInput,
  type RecordActionPlan,
} from './recordActionPlan'

/**
 * "What you can do" at the end of a record page (#4210): contact an official of the place, then follow it (decision,
 * meeting, board); follow the topic (bill, question, topic); give to a nonprofit (organization). Everything shown comes
 * from the record's own fields, so a record without the field simply has no such action, and a record with none shows
 * nothing at all, not even the heading. The reused controls fire their own events; nothing is fired here except
 * `donate_start` on the donate click, the same event the Give line sends.
 * The controls load their data only once the block is near the screen, so a record page loads no slower.
 */
export default function RecordActions(props: RecordActionInput) {
  const full = recordActionPlan(props)
  // Giving is the only thing an organization page offers, so ask whether it is switched on first: otherwise the heading
  // would show with nothing under it.
  const giving = useQuery({ queryKey: ['donations', 'config'], queryFn: fetchDonationConfig, staleTime: 60 * 60_000, retry: 0, enabled: Boolean(full.donate) })
  const ref = useRef<HTMLElement | null>(null)
  const [near, setNear] = useState(false)
  // A decision or meeting names its city but not its place id, so ask for it once the block is near the screen.
  const lookup = placeToLookUp(full)
  const found = useQuery({
    queryKey: ['place', 'by-name', lookup?.state, lookup?.city],
    queryFn: () => fetchPlace(lookup as { state: string; city: string }),
    staleTime: 60 * 60_000,
    retry: 0,
    enabled: near && Boolean(lookup),
  })
  const plan = withPlace(withGiving(full, giving.data), found.data, props.jurisdictionType)
  useEffect(() => {
    const el = ref.current
    if (!el || near) return
    if (typeof IntersectionObserver === 'undefined') {
      setNear(true)
      return
    }
    const io = new IntersectionObserver(
      (entries) => {
        if (entries.some((e) => e.isIntersecting)) {
          setNear(true)
          io.disconnect()
        }
      },
      { rootMargin: '400px' },
    )
    io.observe(el)
    return () => io.disconnect()
  }, [near, plan.officials?.city, plan.place?.id, plan.topic?.slug, plan.donate?.ein])
  if (!hasAnyAction(plan)) return null
  return (
    <section ref={ref} aria-labelledby="record-actions-h" className="mt-6 rounded-lg border border-gray-200 bg-white p-5 text-left" data-testid="record-actions">
      <h2 id="record-actions-h" className="text-lg font-bold text-gray-900">What you can do</h2>
      {near ? <RecordActionsView plan={plan} donationConfig={giving.data} /> : <div className="mt-3 min-h-[44px]" aria-hidden="true" />}
    </section>
  )
}

/** The controls themselves (what the tests render): the main action first, the others after it. */
export function RecordActionsView({ plan, donationConfig }: { plan: RecordActionPlan; donationConfig?: DonationConfig }) {
  return (
    <div className="mt-3 space-y-4 [&_*]:max-w-full">
      {plan.officials && (
        <div data-testid="record-actions-officials">
          <p className="mb-1 text-sm font-semibold text-gray-800">Contact your officials in {plan.officials.city}</p>
          {/* No curated topic on this record: the empty topic is dropped from the analytics event, and the draft reads
              "about local government decisions". */}
          <OfficialActions topic="" stateCode={plan.officials.stateCode} city={plan.officials.city} subject={GENERAL_SUBJECT} />
        </div>
      )}
      {plan.place && (
        <div data-testid="record-actions-place">
          <FollowTargetButton targetType="place" targetId={plan.place.id} name={plan.place.name} showCount={false} />
        </div>
      )}
      {plan.topic && (
        <div data-testid="record-actions-topic">
          <FollowTargetButton targetType="topic" targetId={plan.topic.slug} name={plan.topic.name} showCount={false} />
        </div>
      )}
      {plan.donate && <DonateLinkView nonprofit={plan.donate} config={donationConfig} />}
    </div>
  )
}

/** A link to give to the nonprofit through Every.org; hidden while donations are not turned on (the Give line's switch). */
export function DonateLinkView({ nonprofit, config }: { nonprofit: NonNullable<RecordActionPlan['donate']>; config: DonationConfig | undefined }) {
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
        className="inline-flex min-h-[44px] items-center rounded-lg bg-[#354F52] px-4 py-2 text-sm font-semibold text-white hover:bg-[#2b4043]"
      >
        Give to {nonprofit.name} ↗
      </a>
      <p className="mt-1 text-sm text-gray-600">Opens Every.org, which handles the payment. We never see your card.</p>
    </div>
  )
}

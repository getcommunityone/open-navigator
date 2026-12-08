import { useQuery } from '@tanstack/react-query'
import { fetchDonationConfig } from '../../api/donations'
import { gaClientId, track } from '../../lib/analytics'
import { everyOrgDonateUrl, newPartnerDonationId } from '../../utils/donateLink'

interface Props {
  /** The conversion event that just fired, e.g. `add_public_hearing`. */
  action: string
  topic: string
  stateCode: string | null
}

/**
 * "Support CommunityOne" after an action (#2348), through Every.org: we never touch card data or hold funds. Hidden until
 * the owner sets CommunityOne's Every.org page. The link is built at click time, so each click gets its own
 * `partner_donation_id`. Opening it is `donate_start` (engagement); the completed donation is reported by the server.
 * "Give to <organization>" waits for a verified EIN on the record (#2364).
 */
export default function GiveLine({ action, topic, stateCode }: Props) {
  const q = useQuery({ queryKey: ['donations', 'config'], queryFn: fetchDonationConfig, staleTime: 60 * 60_000, retry: 0 })
  const slug = q.data?.enabled ? q.data.communityone_slug : null
  if (!slug) return null
  const open = (e: React.MouseEvent<HTMLAnchorElement>) => {
    const url = everyOrgDonateUrl({
      identifier: slug,
      action,
      topic,
      stateCode,
      recipient: 'communityone',
      webhookToken: q.data?.webhook_token ?? null,
      gaClientId: gaClientId(),
      partnerDonationId: newPartnerDonationId(),
    })
    if (!url) {
      e.preventDefault()
      return
    }
    e.currentTarget.href = url
    track('donate_start', { content_type: action, method: 'communityone', topic, state_code: stateCode ?? undefined })
  }
  return (
    <p className="ma-note ma-give" data-testid="give-line">
      Done. If this helped, you can{' '}
      <a href={`https://www.every.org/${encodeURIComponent(slug)}#donate`} target="_blank" rel="noopener noreferrer" onClick={open}>
        support CommunityOne ↗
      </a>{' '}
      through Every.org, which handles the payment.
    </p>
  )
}

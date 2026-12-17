import { useQuery } from '@tanstack/react-query'
import { fetchDonationConfig, type DonationConfig } from '../../api/donations'
import { gaClientId, track } from '../../lib/analytics'
import { everyOrgDonateUrl, newPartnerDonationId } from '../../utils/donateLink'
import DollarAsk from './DollarAsk'

/** The organization an action is about, as served with its verified EIN or Every.org slug (#2364). */
export interface GiveNonprofit {
  ein: string | null
  everyorgSlug: string | null
  name: string
}

interface Props {
  /** The conversion event that just fired, e.g. `add_public_hearing`; empty when the ask ends a page instead. */
  action: string
  topic: string
  stateCode: string | null
  /** The action's nonprofit; "Give to <name>" shows only when it has an EIN or an Every.org slug (#2364). */
  nonprofit?: GiveNonprofit | null
  /** The question before the $1 ask. The default follows an action; a page that ends with it gives its own. */
  lead?: string
}

/**
 * The Every.org identifier to give to: the slug when we know it, else the 9-digit EIN (dashes dropped). Null when the
 * record has neither, or only a malformed one, so the line stays hidden rather than guessing (#2364).
 */
export function nonprofitIdentifier(n: GiveNonprofit | null | undefined): string | null {
  if (!n || !n.name?.trim()) return null
  const slug = n.everyorgSlug?.trim()
  if (slug && /^[a-z0-9][a-z0-9-]{0,99}$/i.test(slug)) return slug
  const ein = n.ein?.replace(/-/g, '').trim()
  if (ein && /^\d{9}$/.test(ein)) return ein
  return null
}

/**
 * Giving after an action (#2348): CommunityOne's $1 a year ask (#4224, through Zeffy), and a link to the action's own
 * nonprofit when it has a verified EIN or Every.org slug (#2364). The nonprofit link goes through Every.org and waits for
 * the owner's Every.org switch. It is built at click time, so each click gets its own `partner_donation_id`. Opening
 * either is `donate_start` (engagement). We never touch card data or hold funds.
 */
export default function GiveLine({ action, topic, stateCode, nonprofit, lead }: Props) {
  const giveTo = nonprofitIdentifier(nonprofit)
  const q = useQuery({
    queryKey: ['donations', 'config'],
    queryFn: fetchDonationConfig,
    staleTime: 60 * 60_000,
    retry: 0,
    enabled: giveTo != null,
  })
  return (
    <>
      <GiveNonprofitLine config={q.data} action={action} topic={topic} stateCode={stateCode} nonprofit={nonprofit} />
      <DollarAsk action={action} topic={topic} stateCode={stateCode} lead={lead} />
    </>
  )
}

export function GiveNonprofitLine({
  config,
  action,
  topic,
  stateCode,
  nonprofit,
}: Omit<Props, 'lead'> & { config: DonationConfig | undefined }) {
  const giveTo = nonprofitIdentifier(nonprofit)
  if (!config?.enabled || !giveTo || !nonprofit) return null
  const open = (e: React.MouseEvent<HTMLAnchorElement>) => {
    const url = everyOrgDonateUrl({
      identifier: giveTo,
      action,
      topic,
      stateCode,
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
    track('donate_start', {
      content_type: action || undefined,
      method: 'nonprofit',
      topic: topic || undefined,
      state_code: stateCode ?? undefined,
    })
  }
  return (
    <p className="ma-note ma-give" data-testid="give-line">
      You can also{' '}
      <a
        href={`https://www.every.org/${encodeURIComponent(giveTo)}#donate`}
        target="_blank"
        rel="noopener noreferrer"
        onClick={open}
        data-give="nonprofit"
      >
        give to {nonprofit.name.trim()} ↗
      </a>{' '}
      through Every.org, which handles the payment.
    </p>
  )
}

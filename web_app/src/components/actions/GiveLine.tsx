import { useQuery } from '@tanstack/react-query'
import { fetchDonationConfig, type DonationConfig } from '../../api/donations'
import { gaClientId, track } from '../../lib/analytics'
import { everyOrgDonateUrl, newPartnerDonationId, type Recipient } from '../../utils/donateLink'

/** The organization an action is about, as served with its verified EIN or Every.org slug (#2364). */
export interface GiveNonprofit {
  ein: string | null
  everyorgSlug: string | null
  name: string
}

interface Props {
  /** The conversion event that just fired, e.g. `add_public_hearing`; empty when the line doesn't follow one. */
  action: string
  topic: string
  stateCode: string | null
  /** The action's nonprofit; "Give to <name>" shows only when it has an EIN or an Every.org slug (#2364). */
  nonprofit?: GiveNonprofit | null
  /** The words before the link. The default follows an action; a page that ends with the line gives its own (#4204). */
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
 * "Support CommunityOne" after an action (#2348), through Every.org: we never touch card data or hold funds. Hidden until
 * the owner sets CommunityOne's Every.org page. The link is built at click time, so each click gets its own
 * `partner_donation_id`. Opening it is `donate_start` (engagement); the completed donation is reported by the server.
 * "Give to <organization>" joins it when the action's nonprofit has a verified EIN or Every.org slug (#2364); it waits
 * for the same switch, so nothing about giving shows before the owner turns it on.
 */
export default function GiveLine({ action, topic, stateCode, nonprofit, lead }: Props) {
  const q = useQuery({ queryKey: ['donations', 'config'], queryFn: fetchDonationConfig, staleTime: 60 * 60_000, retry: 0 })
  return <GiveLineView config={q.data} action={action} topic={topic} stateCode={stateCode} nonprofit={nonprofit} lead={lead} />
}

export function GiveLineView({
  config,
  action,
  topic,
  stateCode,
  nonprofit,
  lead = 'Done. If this helped, you can',
}: Props & { config: DonationConfig | undefined }) {
  const slug = config?.enabled ? config.communityone_slug : null
  if (!slug) return null
  const giveTo = nonprofitIdentifier(nonprofit)
  const open = (identifier: string, recipient: Recipient) => (e: React.MouseEvent<HTMLAnchorElement>) => {
    const url = everyOrgDonateUrl({
      identifier,
      action,
      topic,
      stateCode,
      recipient,
      webhookToken: config?.webhook_token ?? null,
      gaClientId: gaClientId(),
      partnerDonationId: newPartnerDonationId(),
    })
    if (!url) {
      e.preventDefault()
      return
    }
    e.currentTarget.href = url
    track('donate_start', { content_type: action, method: recipient, topic, state_code: stateCode ?? undefined })
  }
  const link = (identifier: string, recipient: Recipient, label: string) => (
    <a
      href={`https://www.every.org/${encodeURIComponent(identifier)}#donate`}
      target="_blank"
      rel="noopener noreferrer"
      onClick={open(identifier, recipient)}
      data-give={recipient}
    >
      {label} ↗
    </a>
  )
  return (
    <p className="ma-note ma-give" data-testid="give-line">
      {lead}{' '}
      {giveTo && nonprofit ? (
        <>
          {link(giveTo, 'nonprofit', `give to ${nonprofit.name.trim()}`)} or{' '}
        </>
      ) : null}
      {link(slug, 'communityone', 'support CommunityOne')} through Every.org, which handles the payment.
    </p>
  )
}

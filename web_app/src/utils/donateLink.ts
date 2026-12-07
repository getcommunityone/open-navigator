/**
 * Every.org donate links tied to the action that prompted them (#2348). Format from Every.org's docs:
 * `https://www.every.org/<slug-or-EIN>?…#donate`, with `partner_donation_id`, `partner_metadata` (base64 JSON, forwarded to
 * our webhook) and `webhook_token`. Only coded values go in the metadata: no name, email or free text.
 */
export type Recipient = 'nonprofit' | 'communityone'

export interface DonateLinkInput {
  /** Every.org slug or 9-digit EIN of the recipient. */
  identifier: string
  /** The conversion event the donation follows, e.g. `add_public_hearing`. */
  action: string
  topic: string
  stateCode: string | null
  recipient: Recipient
  webhookToken: string | null
  gaClientId: string | null
  partnerDonationId: string
}

const toBase64 = (s: string) =>
  typeof btoa === 'function' ? btoa(s) : (globalThis as unknown as { Buffer: { from(s: string): { toString(e: string): string } } }).Buffer.from(s).toString('base64')

export function partnerMetadata(i: Pick<DonateLinkInput, 'action' | 'topic' | 'stateCode' | 'recipient' | 'gaClientId'>): string {
  // Every value is a short ASCII code, so plain btoa is safe.
  return toBase64(JSON.stringify({ action: i.action, topic: i.topic, state_code: i.stateCode, recipient: i.recipient, ga_client_id: i.gaClientId }))
}

export function everyOrgDonateUrl(i: DonateLinkInput): string | null {
  const id = i.identifier.trim()
  if (!/^[a-z0-9][a-z0-9-]{0,99}$/i.test(id)) return null
  const p = new URLSearchParams({ partner_donation_id: i.partnerDonationId, partner_metadata: partnerMetadata(i) })
  if (i.webhookToken) p.set('webhook_token', i.webhookToken)
  return `https://www.every.org/${encodeURIComponent(id)}?${p.toString()}#donate`
}

/** A random id per click, so the webhook can match a donation to the link that started it. */
export function newPartnerDonationId(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  const h = Array.from({ length: 32 }, () => Math.floor(Math.random() * 16).toString(16)).join('')
  return `${h.slice(0, 8)}-${h.slice(8, 12)}-4${h.slice(13, 16)}-a${h.slice(17, 20)}-${h.slice(20, 32)}`
}

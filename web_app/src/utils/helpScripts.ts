/**
 * Words for a local help listing (#2367): a text and a voice message for someone you're helping, and what to ask on the
 * call. Built only from the listing's own fields (`homeless_resource`). A domestic violence shelter's withheld address is
 * never included, and nothing is sent or stored.
 */
import type { AnalyticsEvent } from '../lib/analytics'

export interface HelpForScript {
  name: string
  phone: string | null
  city: string | null
  state_code: string | null
  address: string | null
  /** A domestic violence shelter: its address is never repeated. */
  location_withheld: boolean
  website_url: string | null
}

const place = (r: HelpForScript) => [r.city, r.state_code].filter(Boolean).join(', ')
const address = (r: HelpForScript) => (r.location_withheld ? null : r.address)
const site = (u: string | null) => (u && /^https?:\/\//i.test(u) ? u : null)

/** A text with the listing: name, phone, where, website, and to call first. */
export function helpText(r: HelpForScript): string {
  const where = [address(r), place(r)].filter(Boolean).join(', ')
  return [r.name, r.phone ? `Phone: ${r.phone}` : null, where || null, site(r.website_url)].filter(Boolean).join('. ') + '. Call first to check they can help.'
}

/** The same listing as a voice message: no link to spell out. */
export function helpVoiceScript(r: HelpForScript): string {
  const where = place(r) ? ` in ${place(r)}` : ''
  const phone = r.phone ? ` Their number is ${r.phone}.` : ''
  return `Hi, it's me. I found a place that might help: ${r.name}${where}.${phone} It's worth calling first to check they can help and what to bring. I'll text you the details too.`
}

/** What to ask on the call, for yourself or for someone you're helping. */
export function helpCallScript(r: HelpForScript, tag: string): string {
  const ask =
    tag === 'health_care'
      ? "I'd like to book a visit. Are you taking new patients? Do you see people without insurance, or on a sliding fee? What should we bring to the first visit?"
      : tag === 'food_pantry'
      ? 'When are you open, and who can come? What should we bring?'
      : tag === 'transitional_housing'
      ? 'Are you taking applications? Who can apply, how long is the wait, and what should we bring?'
      : 'Do you have room tonight? What should we bring, and is there a time to arrive by?'
  return `Hi, I'm calling ${r.name}, for myself or for someone I'm helping. ${ask} Thank you.`
}

/** The conversions for a listing (#2323): a health center under Health care, otherwise a shelter or other help. */
export function helpEvents(tag: string): { call: AnalyticsEvent; share: AnalyticsEvent; content: string } {
  return tag === 'health_care'
    ? { call: 'call_health_center', share: 'share_health_center', content: 'health_center' }
    : { call: 'contact_shelter', share: 'share_shelter', content: 'shelter' }
}

/** "Dec 7, 2026" from a listing's as-of date (read at noon so no time zone moves the day); null without one. */
export function asOfDate(iso: string | null | undefined): string | null {
  if (!iso) return null
  const t = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(t.getTime()) ? null : t.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

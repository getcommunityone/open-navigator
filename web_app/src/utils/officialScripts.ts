/**
 * Contact your official (#2360, part of #2305): the call script, the email draft and the message to send someone else.
 * Pure, from a real `contact_official` record. Only the official contact the source publishes is used; a field the
 * record doesn't have is left out. Nothing is sent from the site: the reader's phone or mail app does it.
 */
import type { OfficialContact } from '../api/officialContacts'

export type OfficialForScript = Pick<OfficialContact, 'name' | 'office' | 'district' | 'phone' | 'email' | 'contact_url' | 'jurisdiction'>

const clean = (s: string | null | undefined) => (s ?? '').replace(/\s+/g, ' ').trim()

/** "Mayor Pat Example", "Council Member Lee Sample (District 3)". */
export function officialLabel(o: Pick<OfficialForScript, 'name' | 'office' | 'district'>): string {
  const office = clean(o.office)
  const district = clean(o.district)
  const head = office && !office.toLowerCase().includes(o.name.toLowerCase()) ? `${office} ${o.name}` : o.name
  return district && !/district/i.test(office) ? `${head} (District ${district.replace(/^district\s*/i, '')})` : head
}

/** The place the official serves, without a source's " Government" suffix. */
export function servedPlace(o: Pick<OfficialForScript, 'jurisdiction'>, fallback: string): string {
  return clean(o.jurisdiction).replace(/\s+government$/i, '') || fallback
}

/** `tel:` link: digits and a leading + only. Null when the record has no usable number. */
export function telHref(phone: string | null | undefined): string | null {
  const digits = clean(phone).replace(/(?:ext\.?|x)\s*\d+$/i, '').replace(/[^\d+]/g, '')
  return digits.replace(/\D/g, '').length >= 7 ? `tel:${digits}` : null
}

/** What to say on the phone: who you are, where you live, the topic, and the ask. Brackets are for the reader to fill. */
export function callScript(o: OfficialForScript, subject: string, place: string): string {
  const where = servedPlace(o, place)
  return [
    `Hello, my name is [your name] and I live in ${where}.`,
    `I'm calling ${officialLabel(o)} about ${subject}.`,
    `I'd like to know where the ${o.office && /mayor/i.test(o.office) ? 'mayor' : 'council'} stands, and when it will come up at a public meeting.`,
    "[Say in a sentence what you'd like them to do.]",
    'Thank you for your time.',
  ].join(' ')
}

/** The email subject and body, for a `mailto:` link. */
export function emailDraft(o: OfficialForScript, subject: string, place: string): { subject: string; body: string } {
  const where = servedPlace(o, place)
  return {
    subject: `${subject[0]?.toUpperCase() ?? ''}${subject.slice(1)} in ${where}`,
    body: [
      `Dear ${officialLabel(o)},`,
      '',
      `I live in ${where} and I'm writing about ${subject}.`,
      "[Say in a few sentences what you'd like them to do, and why it matters to you.]",
      '',
      'Could you tell me where you stand, and when it will be discussed at a public meeting?',
      '',
      'Thank you,',
      '[your name]',
    ].join('\n'),
  }
}

export function mailtoHref(email: string | null | undefined, draft: { subject: string; body: string }): string | null {
  const to = clean(email)
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(to)) return null
  return `mailto:${to}?subject=${encodeURIComponent(draft.subject)}&body=${encodeURIComponent(draft.body)}`
}

/** The message to send someone you're helping: who to contact, how, and about what. */
export function officialShareText(o: OfficialForScript, subject: string, place: string): string {
  return [
    `If you want to speak up about ${subject} in ${servedPlace(o, place)}, you can contact ${officialLabel(o)}:`,
    clean(o.phone) ? `Call ${clean(o.phone)}` : '',
    clean(o.email) ? `Email ${clean(o.email)}` : '',
    !clean(o.phone) && !clean(o.email) && clean(o.contact_url) ? clean(o.contact_url) : '',
  ]
    .filter(Boolean)
    .join('\n')
}

/** A script to leave as a voicemail for someone you're helping, telling them who to call. No link to read out. */
export function officialVoiceScript(o: OfficialForScript, subject: string, place: string): string {
  const how = clean(o.phone) ? `You can call them at ${clean(o.phone)}` : clean(o.email) ? `You can email them at ${clean(o.email)}` : 'I can send you how to reach them'
  return `Hi, it's me. If you want to speak up about ${subject} in ${servedPlace(o, place)}, the person to contact is ${officialLabel(o)}. ${how}. I can send you a short script for what to say.`
}

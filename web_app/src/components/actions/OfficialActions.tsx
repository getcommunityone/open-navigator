import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchOfficialContacts, type OfficeContact, type OfficialContact } from '../../api/officialContacts'
import { track, type ShareMethod } from '../../lib/analytics'
import { smsHref } from '../../utils/actionScripts'
import { officialActionEvents, type TrackCall } from '../../utils/officialActionEvents'
import {
  callScript,
  emailDraft,
  mailtoHref,
  officialLabel,
  officialShareText,
  officialVoiceScript,
  servedPlace,
  telHref,
} from '../../utils/officialScripts'
import GiveLine from './GiveLine'
import './MeetingActions.css'

interface Props {
  topic: string
  stateCode: string
  city: string
  /** The topic in words ("data centers"). */
  subject: string
  /**
   * Contacting an official is the page's main action (#4252): one official shows, with Call (or Email, without a phone) as
   * the filled button, and the others open on request.
   */
  lead?: boolean
}

const SHOWN = 3

/** The first few officials, each with its actions; the rest open on request (#5820). */
export function OfficialList({ officials, topic, stateCode, city, subject, lead = false }: Props & { officials: OfficialContact[] }) {
  const [all, setAll] = useState(false)
  const shown = all ? officials : officials.slice(0, lead ? 1 : SHOWN)
  const more = officials.length - shown.length
  return (
    <>
      <ul className="np-list" data-testid="official-actions">
        {shown.map((o, i) => (
          <li key={o.official_id} className="np-item">
            <OfficialRow official={o} topic={topic} stateCode={stateCode} city={city} subject={subject} lead={lead && i === 0} />
          </li>
        ))}
      </ul>
      {more > 0 && (
        <button type="button" className="min-h-[44px] text-sm font-semibold text-teal-800 underline" onClick={() => setAll(true)}>
          Show {more} more {more === 1 ? 'official' : 'officials'}
        </button>
      )}
    </>
  )
}

/**
 * Contact your official (#2360, part of #2305): the place's current local officials with an official phone or email,
 * each with Call (and a script), Email (a draft) and Send to someone. Each control fires its key event:
 * `call_representative`, `email_representative`, `share_representative` with `method`, and `send_text` with a text.
 * Only official contacts are shown, and nothing is sent from the site.
 */
export default function OfficialActions({ topic, stateCode, city, subject, lead = false }: Props) {
  const q = useQuery({
    queryKey: ['officials', 'contacts', stateCode, city],
    queryFn: () => fetchOfficialContacts(stateCode, city),
    staleTime: 30 * 60_000,
    retry: 1,
  })
  if (q.isPending) return <p className="sc-note" role="status">Loading who to contact…</p>
  if (q.isError) return <p className="sc-note">Who to contact could not be loaded right now.</p>
  const officials = q.data?.officials ?? []
  if (!q.data?.available || officials.length === 0) {
    return (
      <>
        <p className="sc-note">No official phone or email for {city}&apos;s officials is on record yet.</p>
        <OfficeContactLine contact={q.data?.office_contact ?? null} city={city} />
      </>
    )
  }
  return <OfficialList officials={officials} topic={topic} stateCode={stateCode} city={city} subject={subject} lead={lead} />
}

/**
 * "Call city hall" (#2481): when no official has a direct line, the place's general office phone and email, with the
 * page it came from. Renders nothing when we hold neither, so nothing is made up.
 */
export function OfficeContactLine({ contact, city }: { contact: OfficeContact | null; city: string }) {
  const tel = telHref(contact?.phone ?? null)
  const email = contact?.email ?? null
  if (!contact || (!tel && !email)) return null
  return (
    <p className="sc-note" data-testid="office-contact">
      {tel ? (
        <a href={tel}>Call {city} city hall: {contact.phone}</a>
      ) : null}
      {tel && email ? ' · ' : null}
      {email ? <a href={`mailto:${email}`}>Email {city} city hall</a> : null}
      {contact.source_url ? (
        <>
          {' '}
          (<a href={contact.source_url} target="_blank" rel="noopener noreferrer">source</a>)
        </>
      ) : null}
    </p>
  )
}

function OfficialRow({ official: o, topic, stateCode, city, subject, lead = false }: { official: OfficialContact } & Omit<Props, never>) {
  const [open, setOpen] = useState<'call' | 'email' | 'send' | null>(null)
  const [script, setScript] = useState(false)
  const [copied, setCopied] = useState<string | null>(null)
  const ev = officialActionEvents(topic, stateCode)
  // #2348: once a key event fires, the Give line follows it, tied to that action.
  const [done, setDone] = useState<string | null>(null)
  const fire = (list: TrackCall[]) => {
    list.forEach(([name, params]) => track(name, params))
    const conversion = list.find(([name]) => name !== 'select_content' && name !== 'send_text')
    if (conversion) setDone(conversion[0])
  }
  const toggle = (which: 'call' | 'email' | 'send') => {
    const next = open === which ? null : which
    setOpen(next)
    if (next) fire(ev.open)
  }
  const tel = telHref(o.phone)
  const draft = emailDraft(o, subject, city)
  const mailto = mailtoHref(o.email, draft)
  const shareText = officialShareText(o, subject, city)
  const shared = (method: ShareMethod) => fire(ev.share(method))
  const copy = async (text: string, what: string, method: ShareMethod | null) => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(what)
      if (method) shared(method)
    } catch {
      setCopied(null)
    }
  }
  const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'

  return (
    <>
      <p className="np-name">{officialLabel(o)}</p>
      <p className="up-meta">{servedPlace(o, city)}{o.phone ? ` · ${o.phone}` : ''}{o.email ? ` · ${o.email}` : ''}</p>
      <div className="ma">
        <div className="ma-row">
          {tel && (
            <button type="button" className={lead ? 'ma-btn ma-btn-lead' : 'ma-btn'} aria-expanded={open === 'call'} onClick={() => toggle('call')}>
              📞 Call
            </button>
          )}
          {mailto && (
            <button type="button" className={lead && !tel ? 'ma-btn ma-btn-lead' : 'ma-btn'} aria-expanded={open === 'email'} onClick={() => toggle('email')}>
              ✉️ Email
            </button>
          )}
          <button type="button" className="ma-btn" aria-expanded={open === 'send'} onClick={() => toggle('send')}>
            💬 Send to someone
          </button>
        </div>
        {open === 'call' && tel && (
          <div className="ma-panel">
            <div className="ma-script">
              <p>{callScript(o, subject, city)}</p>
            </div>
            <a className="ma-opt" href={tel} onClick={() => fire(ev.call)}>
              Call {o.phone}
            </a>
          </div>
        )}
        {open === 'email' && mailto && (
          <div className="ma-panel">
            <p className="ma-note">Opens your email app with a draft to {o.email}. Fill in the brackets before you send it.</p>
            <a className="ma-opt" href={mailto} onClick={() => fire(ev.email)}>
              Write the email
            </a>
          </div>
        )}
        {open === 'send' && (
          <div className="ma-panel">
            <p className="ma-note">For someone you&apos;re helping: they get who to contact and how. You choose who on your own phone; we never see the number.</p>
            <a className="ma-opt" href={smsHref(shareText)} onClick={() => shared('text')}>
              Text it
            </a>
            <button type="button" className="ma-opt" aria-expanded={script} onClick={() => setScript(!script)}>
              Voice message script
            </button>
            <button type="button" className="ma-opt" onClick={() => void copy(shareText, 'message', 'copy')}>
              {copied === 'message' ? 'Copied ✓' : 'Copy the message'}
            </button>
            {canShare && (
              <button
                type="button"
                className="ma-opt"
                onClick={() => {
                  navigator.share({ text: shareText }).then(() => shared('native'), () => undefined)
                }}
              >
                Share…
              </button>
            )}
            {script && (
              <div className="ma-script">
                <p>{officialVoiceScript(o, subject, city)}</p>
                <button type="button" className="ma-opt" onClick={() => void copy(officialVoiceScript(o, subject, city), 'script', 'voice_script')}>
                  {copied === 'script' ? 'Copied ✓' : 'Copy the script'}
                </button>
              </div>
            )}
          </div>
        )}
        {done && <GiveLine action={done} topic={topic} stateCode={stateCode} />}
      </div>
    </>
  )
}

import { useState } from 'react'
import type { UpcomingItem } from '../../api/topicUpcoming'
import { track, type ShareMethod } from '../../lib/analytics'
import { meetingActionEvents, type TrackCall } from '../../utils/meetingActionEvents'
import { googleCalendarUrl, icsFileName, meetingIcs, meetingText, smsHref, voiceScript } from '../../utils/actionScripts'
import GiveLine from './GiveLine'
import './MeetingActions.css'

interface Props {
  item: UpcomingItem
  /** Topic slug, sent with each event. */
  topic: string
  /** The topic in words ("data centers"), used in the message. */
  subject: string
  /** Add to calendar is the page's main action, so it is the filled button (#4252). */
  lead?: boolean
}

/**
 * Add to calendar and Send to someone on one upcoming item (#2353, part of #2305). Each control fires its key event
 * (#2323, #2325): `add_*` for the reader, `share_*` with `method` for someone they're helping, and `send_text` with every
 * text. Opening Send to someone is funnel step 3 (`select_content`, `action_open`). Nothing is sent from here: the
 * reader's own phone, calendar or clipboard does it, and no number or message is stored or reported.
 */
export default function MeetingActions({ item, topic, subject, lead = false }: Props) {
  const [open, setOpen] = useState<'calendar' | 'send' | null>(null)
  const [script, setScript] = useState(false)
  const [copied, setCopied] = useState<'message' | 'script' | null>(null)
  const ev = meetingActionEvents(item, topic)
  // #2348: once a key event fires, the Give line follows it, tied to that action.
  const [done, setDone] = useState<string | null>(null)
  const fire = (list: TrackCall[]) => {
    list.forEach(([name, params]) => track(name, params))
    const conversion = list.find(([name]) => name !== 'select_content' && name !== 'send_text')
    if (conversion) setDone(conversion[0])
  }
  const message = meetingText(item, subject)
  const added = () => fire(ev.add)
  const shared = (method: ShareMethod) => fire(ev.share(method))
  const toggle = (which: 'calendar' | 'send') => {
    const next = open === which ? null : which
    setOpen(next)
    if (next === 'send') fire(ev.open)
  }
  const downloadIcs = () => {
    const blob = new Blob([meetingIcs(item, subject, new Date())], { type: 'text/calendar;charset=utf-8' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = icsFileName(item)
    document.body.appendChild(a)
    a.click()
    a.remove()
    setTimeout(() => URL.revokeObjectURL(url), 1000)
    added()
  }
  const copy = async (text: string, what: 'message' | 'script') => {
    try {
      await navigator.clipboard.writeText(text)
      setCopied(what)
      shared(what === 'script' ? 'voice_script' : 'copy')
    } catch {
      setCopied(null)
    }
  }
  const canShare = typeof navigator !== 'undefined' && typeof navigator.share === 'function'
  const nativeShare = async () => {
    try {
      await navigator.share({ title: item.title ?? undefined, text: message })
      shared('native')
    } catch {
      // Cancelled: nothing was sent, so nothing is counted.
    }
  }

  return (
    <div className="ma" data-testid="meeting-actions">
      <div className="ma-row">
        <button type="button" className={lead ? 'ma-btn ma-btn-lead' : 'ma-btn'} aria-expanded={open === 'calendar'} onClick={() => toggle('calendar')}>
          📅 Add to calendar
        </button>
        <button type="button" className="ma-btn" aria-expanded={open === 'send'} onClick={() => toggle('send')}>
          💬 Send to someone
        </button>
      </div>
      {open === 'calendar' && (
        <div className="ma-panel">
          <a className="ma-opt" href={googleCalendarUrl(item, subject)} target="_blank" rel="noopener noreferrer" onClick={added}>
            Google Calendar ↗
          </a>
          <button type="button" className="ma-opt" onClick={downloadIcs}>
            Apple or Outlook (calendar file)
          </button>
        </div>
      )}
      {open === 'send' && (
        <div className="ma-panel">
          <p className="ma-note">For someone you&apos;re helping: a parent, a neighbour, a friend. You choose who on your own phone; we never see the number.</p>
          <a className="ma-opt" href={smsHref(message)} onClick={() => shared('text')}>
            Text it
          </a>
          <button type="button" className="ma-opt" aria-expanded={script} onClick={() => setScript(!script)}>
            Voice message script
          </button>
          <button type="button" className="ma-opt" onClick={() => void copy(message, 'message')}>
            {copied === 'message' ? 'Copied ✓' : 'Copy the message'}
          </button>
          {canShare && (
            <button type="button" className="ma-opt" onClick={() => void nativeShare()}>
              Share…
            </button>
          )}
          {script && (
            <div className="ma-script">
              <p>{voiceScript(item, subject)}</p>
              <button type="button" className="ma-opt" onClick={() => void copy(voiceScript(item, subject), 'script')}>
                {copied === 'script' ? 'Copied ✓' : 'Copy the script'}
              </button>
            </div>
          )}
        </div>
      )}
      {done && <GiveLine action={done} topic={topic} stateCode={item.state_code} />}
    </div>
  )
}

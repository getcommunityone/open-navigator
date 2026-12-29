import { useEffect, useState } from 'react'
import { createPortal } from 'react-dom'
import { Link, useLocation } from 'react-router-dom'
import { Bell, X } from 'lucide-react'
import { useNotice } from '../lib/notice'
import { ALERTS_PATH, bellLabel, toastAllowedOn, toastText, useSiteAlerts } from '../lib/siteAlerts'
import './AlertBell.css'

const SHOWN_KEY = 'alerts_message_shown'
const SHOW_FOR_MS = 10_000

function shownThisVisit(): boolean {
  try {
    return sessionStorage.getItem(SHOWN_KEY) === '1'
  } catch {
    return true // no storage to remember it in: never repeat it on every page
  }
}

/** The small message at the bottom of the screen. It leaves by itself after ten seconds, unless the reader is on it. */
export function AlertMessage({ text, onClose }: { text: string; onClose: () => void }) {
  const [held, setHeld] = useState(false)
  useEffect(() => {
    if (held) return
    const t = setTimeout(onClose, SHOW_FOR_MS)
    return () => clearTimeout(t)
  }, [held, onClose])
  return (
    <div
      className="alert-message"
      onMouseEnter={() => setHeld(true)}
      onMouseLeave={() => setHeld(false)}
      onFocus={() => setHeld(true)}
      onBlur={() => setHeld(false)}
    >
      <p>{text}</p>
      <Link to={ALERTS_PATH} onClick={onClose}>
        See your alerts
      </Link>
      <button type="button" aria-label="Close this message" onClick={onClose}>
        <X size={18} aria-hidden="true" />
      </button>
    </div>
  )
}

export function BellLink({ unread, current }: { unread: number; current: boolean }) {
  return (
    <Link to={ALERTS_PATH} className="sh-bell" aria-label={bellLabel(unread)} aria-current={current ? 'page' : undefined} data-testid="alert-bell">
      <Bell size={20} aria-hidden="true" />
      {unread > 0 && (
        <span className="sh-bell-count" aria-hidden="true">
          {unread > 99 ? '99+' : unread}
        </span>
      )}
    </Link>
  )
}

/**
 * The header's bell for a signed-in reader (#4295): a link to `/alerts` with how many alerts are new, and one message a visit
 * when there are any. Nothing shows until the server has answered, so the count is never a guess.
 */
export default function AlertBell({ userId }: { userId: number }) {
  const { pathname } = useLocation()
  const { data } = useSiteAlerts(userId)
  const [message, setMessage] = useState<string | null>(null)
  const text = toastText(data)
  const allowed = toastAllowedOn(pathname)
  // One message at a time: this one waits for what the reader just did, then has its ten seconds (#5593).
  const waits = useNotice() !== null
  useEffect(() => {
    if (!text || !allowed || shownThisVisit()) return
    try {
      sessionStorage.setItem(SHOWN_KEY, '1')
    } catch {
      return
    }
    setMessage(text)
  }, [text, allowed])
  const close = useState(() => () => setMessage(null))[0]

  if (!data) return null
  return (
    <>
      <BellLink unread={data.unread} current={pathname === ALERTS_PATH} />
      {/* Always in the page, so a screen reader is listening before the message arrives. */}
      {createPortal(
        <div role="status" className="alert-message-slot">
          {message && allowed && !waits && <AlertMessage text={message} onClose={close} />}
        </div>,
        document.body,
      )}
    </>
  )
}

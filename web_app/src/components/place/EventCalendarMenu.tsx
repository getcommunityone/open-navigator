import { useEffect, useId, useRef, useState } from 'react'
import type { LocalEvent } from '../../api/localEvents'
import { googleCalendarUrl, icsFileName, icsText } from '../../utils/eventCalendar'

/** Hand the reader a calendar file, made in the browser. */
function download(e: LocalEvent) {
  const url = URL.createObjectURL(new Blob([icsText(e)], { type: 'text/calendar;charset=utf-8' }))
  const a = document.createElement('a')
  a.href = url
  a.download = icsFileName(e)
  document.body.appendChild(a)
  a.click()
  a.remove()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

/** `+ Calendar`: Google Calendar, or a file for Apple Calendar and Outlook (#4387). Closes on Escape or a click outside. */
export default function EventCalendarMenu({ event }: { event: LocalEvent }) {
  const [open, setOpen] = useState(false)
  const box = useRef<HTMLDivElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const menuId = useId()

  useEffect(() => {
    if (!open) return
    const away = (e: PointerEvent) => {
      if (!box.current?.contains(e.target as Node)) setOpen(false)
    }
    const key = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault() // Escape closes this menu only, not the page (PageClose)
        setOpen(false)
        button.current?.focus()
      }
    }
    document.addEventListener('pointerdown', away)
    document.addEventListener('keydown', key)
    return () => {
      document.removeEventListener('pointerdown', away)
      document.removeEventListener('keydown', key)
    }
  }, [open])

  return (
    <div className="event-row__calendar" ref={box} data-keeps-escape={open ? '' : undefined}>
      <button
        ref={button}
        type="button"
        className="event-row__button"
        aria-expanded={open}
        aria-controls={menuId}
        onClick={() => setOpen((o) => !o)}
      >
        + Calendar
      </button>
      {open && (
        <ul id={menuId} className="event-row__menu" aria-label={`Add ${event.title} to your calendar`}>
          <li>
            <a href={googleCalendarUrl(event)} target="_blank" rel="noopener noreferrer" onClick={() => setOpen(false)}>
              Google Calendar
            </a>
          </li>
          <li>
            <button
              type="button"
              onClick={() => {
                download(event)
                setOpen(false)
              }}
            >
              Apple or Outlook (.ics file)
            </button>
          </li>
        </ul>
      )}
    </div>
  )
}

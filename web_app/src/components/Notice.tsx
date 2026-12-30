// The one short message at the bottom of the screen (#5593): what a press of Save, Follow or Remove did, with Undo. It
// leaves by itself, but never while the reader is on it. Layout and Home each draw it once. Reels draws it in its own line
// above the clip (`line`), where it covers no button, and Settings inside its panel (`panel`), which lies over the page.
import { useEffect, useRef, type MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { clearNotice, NOTICE_MS, undoNotice, useNotice, type ShownNotice } from '../lib/notice'
import './Notice.css'

/** A dialog covers the message (the town question can open right after signing in), so it waits until that closes. */
const covered = (message: Element | null) =>
  [...document.querySelectorAll('[role="dialog"][aria-modal="true"]')].some((dialog) => !dialog.contains(message))

export function NoticeMessage({ notice }: { notice: ShownNotice }) {
  const { id, text, undo, link, from } = notice
  const box = useRef<HTMLDivElement>(null)
  // What the reader is on it with. Each is kept apart: a pointer passing over it leaves the keyboard's place in it.
  const pointer = useRef(false)
  const keyboard = useRef(false)

  useEffect(() => {
    let left = NOTICE_MS
    const t = setInterval(() => {
      left = pointer.current || keyboard.current || covered(box.current) ? NOTICE_MS : left - 1000
      if (left <= 0) clearNotice(id)
    }, 1000)
    return () => clearInterval(t)
  }, [id])

  /** Back to what they pressed, or to the same button in a row that Undo put back; else the start of the panel or page. */
  const goBack = () => {
    const name = from?.getAttribute('aria-label')
    const same = from?.isConnected ? from : name ? document.querySelector(`button[aria-label="${CSS.escape(name)}"]`) : null
    ;((same ?? start.current) as HTMLElement | null)?.focus({ preventScroll: true })
  }
  const start = useRef<Element | null>(null)
  useEffect(() => {
    start.current = box.current?.closest('[role="dialog"]')?.querySelector('button, a') ?? document.getElementById('main-content')
  }, [])
  // The message is at the end of the page, too far to Tab to while it is up. So the first Tab from what was pressed goes to
  // it, and Tab again goes back.
  const visited = useRef(false)
  useEffect(() => {
    if (!from) return
    const onTab = (e: KeyboardEvent) => {
      if (e.key !== 'Tab' || e.altKey || e.ctrlKey || e.metaKey) return
      const controls = [...(box.current?.querySelectorAll<HTMLElement>('a, button') ?? [])]
      const on = document.activeElement
      const at = controls.findIndex((c) => c === on)
      if (at === -1) {
        const left = on === from || (!from.isConnected && on === document.body)
        if (e.shiftKey || visited.current || !left || controls.length === 0) return
        visited.current = true
        e.preventDefault()
        controls[0].focus()
      } else if (at === (e.shiftKey ? 0 : controls.length - 1)) {
        e.preventDefault()
        goBack()
      }
    }
    document.addEventListener('keydown', onTab)
    return () => document.removeEventListener('keydown', onTab)
    // `goBack` reads only `from` and refs.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [from])

  return (
    <div
      ref={box}
      className="notice"
      data-testid="notice"
      // Pointer events, not mouse ones: a tap on a phone would count as a mouse that never leaves, and the message would stay.
      onPointerEnter={() => (pointer.current = true)}
      onPointerLeave={() => (pointer.current = false)}
      onFocus={() => (keyboard.current = true)}
      onBlur={() => (keyboard.current = false)}
    >
      <p>{text}</p>
      {link && (
        <Link to={link.to} onClick={() => clearNotice(id)}>
          {link.label}
        </Link>
      )}
      {undo && (
        <button
          type="button"
          data-testid="notice-undo"
          onClick={(e: MouseEvent) => {
            void undoNotice(notice)
            // `detail` is 0 for a press from the keyboard, whose place would go with this button.
            if (e.detail === 0) setTimeout(goBack)
          }}
        >
          Undo
        </button>
      )}
    </div>
  )
}

export default function Notice({ at = 'page' }: { at?: 'page' | 'line' | 'panel' }) {
  const notice = useNotice()
  return (
    // Always in the page, so a screen reader is listening before the message arrives.
    <div role="status" className={`notice-at-${at}`}>
      {notice && <NoticeMessage key={notice.id} notice={notice} />}
    </div>
  )
}

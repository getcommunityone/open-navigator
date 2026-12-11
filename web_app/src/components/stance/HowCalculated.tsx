import { useCallback, useEffect, useId, useLayoutEffect, useRef, useState } from 'react'
import { createPortal } from 'react-dom'
import type { Caption } from '../../utils/storyCaption'

/** What the "i" says: the caption's `method` (a rising headline's arithmetic), else its whole basis (lead and rest). */
export function howCalculatedText(caption: Pick<Caption, 'method' | 'basis'>): string | null {
  return caption.method?.trim() || caption.basis?.trim() || null
}

// A period after one of these, or after a single capital letter (an initial), doesn't end a sentence (#3060).
const NOT_A_SENTENCE_END = /(?:\b(?:St|Mt|Ft|Dr|Jr|Sr|Mr|Mrs|Ms|No|vs|etc|Inc|Co|Ave|Rd|Blvd|Hwy|Twp|Dept|Rep|Sen|Gov|Lt|Hon|Prof|Rev|Gen|Sgt|Supt)|\b[A-Z]|e\.g|i\.e|U\.S)\.$/

/**
 * The explanation as short lines, one sentence each, for the bulleted list (#3060). A sentence ends at ".", "!" or "?"
 * followed by a space and a capital, a digit or an opening quote; abbreviations, initials and decimals don't end one.
 */
export function howCalculatedLines(caption: Pick<Caption, 'method' | 'basis'>): string[] {
  const text = howCalculatedText(caption)
  if (!text) return []
  const lines: string[] = []
  for (const piece of text.split(/(?<=[.!?])\s+(?=[A-Z0-9"“‘'(])/)) {
    const prev = lines[lines.length - 1]
    if (prev !== undefined && NOT_A_SENTENCE_END.test(prev)) lines[lines.length - 1] = `${prev} ${piece}`
    else lines.push(piece)
  }
  return lines.map((l) => l.trim()).filter(Boolean)
}

/** The popover's content: one bullet per sentence, or the sentence alone when there is only one. */
export function HowCalculatedBody({ lines }: { lines: string[] }) {
  if (lines.length === 1) return <span className="how-calculated-line">{lines[0]}</span>
  return (
    <ul className="how-calculated-list">
      {lines.map((line, i) => (
        <li key={i}>{line}</li>
      ))}
    </ul>
  )
}

const GAP = 6
const EDGE = 8

/**
 * A small "i" right after a story's headline (#2597): one tap shows how the headline's number was calculated. A quiet
 * popover, closed by Escape, a tap outside or the "i" again; a real button, so it works by keyboard and on touch.
 *
 * #3060: the popover is drawn at the top of the document (a portal) with fixed coordinates taken from the "i", so no
 * part of the page can paint over it, whatever stacking context the headline sits in. It opens below the "i", or above
 * when there isn't room below, and is kept inside the window; it follows the "i" on scroll and resize.
 */
export default function HowCalculated({ caption, link }: { caption: Pick<Caption, 'method' | 'basis'>; /** A source link shown under the lines (#3112, the survey's publisher page). */ link?: { href: string; label: string } | null }) {
  const [open, setOpen] = useState(false)
  const [pos, setPos] = useState<{ top: number; left: number } | null>(null)
  const root = useRef<HTMLSpanElement>(null)
  const button = useRef<HTMLButtonElement>(null)
  const panel = useRef<HTMLDivElement>(null)
  const panelId = useId()
  const lines = howCalculatedLines(caption)

  const place = useCallback(() => {
    const b = button.current
    const p = panel.current
    if (!b || !p) return
    const r = b.getBoundingClientRect()
    const w = p.offsetWidth
    const h = p.offsetHeight
    const vw = window.innerWidth
    const vh = window.innerHeight
    const left = Math.max(EDGE, Math.min(r.left, vw - w - EDGE))
    const below = r.bottom + GAP
    const top = below + h <= vh - EDGE || r.top - GAP - h < EDGE ? below : r.top - GAP - h
    setPos({ top, left })
  }, [])

  useLayoutEffect(() => {
    if (!open) {
      setPos(null)
      return
    }
    place()
  }, [open, place])

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    const onDown = (e: Event) => {
      const t = e.target as Node
      if (root.current?.contains(t) || panel.current?.contains(t)) return
      setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    window.addEventListener('scroll', place, true)
    window.addEventListener('resize', place)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onDown)
      window.removeEventListener('scroll', place, true)
      window.removeEventListener('resize', place)
    }
  }, [open, place])

  if (!lines.length) return null
  return (
    <span className="how-calculated" ref={root}>
      <button
        ref={button}
        type="button"
        className="how-calculated-btn"
        aria-label="How this was calculated"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
      >
        i
      </button>
      {open &&
        typeof document !== 'undefined' &&
        createPortal(
          <div
            id={panelId}
            ref={panel}
            role="note"
            className="how-calculated-panel"
            // While open, StoryClose leaves Escape to this panel (#3071); a tap in the panel moves focus to body.
            data-keeps-escape-open=""
            // Hidden for the one frame before it is measured, so it never flashes at the top of the page.
            style={pos ? { top: pos.top, left: pos.left } : { top: 0, left: 0, visibility: 'hidden' }}
          >
            <HowCalculatedBody lines={lines} />
            {link && (
              <a className="how-calculated-link" href={link.href} target="_blank" rel="noopener noreferrer">
                {link.label}
              </a>
            )}
          </div>,
          document.body,
        )}
    </span>
  )
}

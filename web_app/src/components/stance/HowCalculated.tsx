import { useEffect, useId, useRef, useState } from 'react'
import type { Caption } from '../../utils/storyCaption'

/** What the "i" says: the caption's `method` (a rising headline's arithmetic), else its whole basis (lead and rest). */
export function howCalculatedText(caption: Pick<Caption, 'method' | 'basis'>): string | null {
  return caption.method?.trim() || caption.basis?.trim() || null
}

/**
 * A small "i" right after a story's headline (#2597): one tap shows how the headline's number was calculated. A quiet
 * popover, closed by Escape, a tap outside or the "i" again; a real button, so it works by keyboard and on touch.
 */
export default function HowCalculated({ caption }: { caption: Pick<Caption, 'method' | 'basis'> }) {
  const [open, setOpen] = useState(false)
  const root = useRef<HTMLSpanElement>(null)
  const panelId = useId()
  const text = howCalculatedText(caption)

  useEffect(() => {
    if (!open) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    const onDown = (e: Event) => {
      if (root.current && !root.current.contains(e.target as Node)) setOpen(false)
    }
    document.addEventListener('keydown', onKey)
    document.addEventListener('pointerdown', onDown)
    return () => {
      document.removeEventListener('keydown', onKey)
      document.removeEventListener('pointerdown', onDown)
    }
  }, [open])

  if (!text) return null
  return (
    <span className="how-calculated" ref={root}>
      <button
        type="button"
        className="how-calculated-btn"
        aria-label="How this was calculated"
        aria-expanded={open}
        aria-controls={panelId}
        onClick={() => setOpen((o) => !o)}
      >
        i
      </button>
      {open && (
        <span id={panelId} role="note" className="how-calculated-panel">
          {text}
        </span>
      )}
    </span>
  )
}

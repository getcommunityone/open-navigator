// The keyboard in a sheet over Reels: it starts inside, stays inside, Escape closes, and it goes back to the button that
// opened the sheet.
import { useEffect, useRef, type KeyboardEvent } from 'react'

const STOPS = 'a[href], button:not([disabled]), select, input, [tabindex="0"]'

export function useSheet(onClose: () => void) {
  const panel = useRef<HTMLDivElement>(null)
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('button')?.focus()
    return () => opener?.focus()
  }, [])
  const onKeyDown = (e: KeyboardEvent) => {
    // The page moves between clips on the arrow keys; in the sheet they scroll it.
    e.stopPropagation()
    if (e.key === 'Escape') return onClose()
    if (e.key !== 'Tab' || !panel.current) return
    const stops = Array.from(panel.current.querySelectorAll<HTMLElement>(STOPS)).filter((el) => el.getClientRects().length > 0)
    const first = stops[0]
    const last = stops[stops.length - 1]
    if (e.shiftKey && (document.activeElement === first || document.activeElement === panel.current)) {
      e.preventDefault()
      last?.focus()
    } else if (!e.shiftKey && document.activeElement === last) {
      e.preventDefault()
      first?.focus()
    }
  }
  return { panel, onKeyDown }
}

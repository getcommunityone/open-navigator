// The keyboard in a sheet over Reels: it starts inside, stays inside, Escape closes, and it goes back to the button that
// opened the sheet. The keys are read on the document, so they still work when the button the reader pressed is gone (a
// place chosen under All meetings) and the focus has fallen back to the page.
import { useEffect, useRef } from 'react'

const STOPS = 'a[href], button:not([disabled]), select, input, [tabindex="0"]'

export function useSheet(onClose: () => void) {
  const panel = useRef<HTMLDivElement>(null)
  const close = useRef(onClose)
  useEffect(() => {
    close.current = onClose
  })
  useEffect(() => {
    const opener = document.activeElement as HTMLElement | null
    panel.current?.querySelector<HTMLElement>('button')?.focus()
    const onKeyDown = (e: KeyboardEvent) => {
      // The page moves between clips on the arrow keys; in the sheet they scroll it.
      e.stopPropagation()
      if (e.key === 'Escape') return close.current()
      if (e.key !== 'Tab' || !panel.current) return
      const stops = Array.from(panel.current.querySelectorAll<HTMLElement>(STOPS)).filter((el) => el.getClientRects().length > 0)
      const first = stops[0]
      const last = stops[stops.length - 1]
      const at = document.activeElement
      const outside = !panel.current.contains(at)
      if (e.shiftKey && (outside || at === first || at === panel.current)) {
        e.preventDefault()
        last?.focus()
      } else if (!e.shiftKey && (outside || at === last)) {
        e.preventDefault()
        first?.focus()
      }
    }
    document.addEventListener('keydown', onKeyDown)
    return () => {
      document.removeEventListener('keydown', onKeyDown)
      opener?.focus()
    }
  }, [])
  return { panel }
}

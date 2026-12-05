import type { KeyboardEvent } from 'react'

const FOCUSABLE = 'a[href], button:not([disabled]), iframe, [tabindex]:not([tabindex="-1"])'

/**
 * Tab order between a story map and its hover card (#1768). The card is drawn in the screen's slot, at the end of the grid, so
 * a plain Tab from the map would first walk the map's own table and controls. Instead: Tab from the map goes straight to
 * the card's first control (when a card is shown), and Shift+Tab from that control goes back to the map. Returns true when it
 * moved focus (the caller then has nothing more to do; the key's default is prevented).
 */
export function tabBetweenMapAndCard(e: KeyboardEvent, svg: SVGSVGElement | null): boolean {
  if (e.key !== 'Tab' || e.ctrlKey || e.altKey || e.metaKey || !svg) return false
  const target = e.target as Element
  const wrap = document.querySelector('.map-hover-wrap')
  if (!wrap) return false
  if (!e.shiftKey && target === svg) {
    const first = wrap.querySelector<HTMLElement>(FOCUSABLE)
    if (!first) return false
    e.preventDefault()
    first.focus()
    return true
  }
  if (e.shiftKey && wrap.contains(target) && wrap.querySelector<HTMLElement>(FOCUSABLE) === target) {
    e.preventDefault()
    svg.focus({ preventScroll: true })
    return true
  }
  return false
}

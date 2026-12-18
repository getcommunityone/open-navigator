import { useEffect, type RefObject } from 'react'

/**
 * #4568: a sideways strip with a hidden scrollbar (the home cards, the story shortcuts, the town tabs) cuts its next item
 * mid-word on a phone and gives no sign that more is there. This marks the strip with `data-more-left` / `data-more-right`
 * while more is hidden that way, and one rule in `index.css` fades that edge. It adds no element, so nothing moves.
 * The edge test is the story carousel's (`StoryLenses.tsx`): 4px of slack at each end.
 */

/** The scroll numbers the edge test reads (an element, or a stand-in in a test). */
export interface ScrollBox {
  scrollLeft: number
  scrollWidth: number
  clientWidth: number
}

/** Whether more is hidden to the left and to the right. */
export function scrollEdges(box: ScrollBox): { left: boolean; right: boolean } {
  return {
    left: box.scrollLeft > 4,
    right: box.scrollLeft < box.scrollWidth - box.clientWidth - 4,
  }
}

/** Sets or clears the two attributes on the strip from its scroll numbers. */
export function markScrollEdges(el: ScrollBox & Pick<Element, 'toggleAttribute'>): void {
  const { left, right } = scrollEdges(el)
  el.toggleAttribute('data-more-left', left)
  el.toggleAttribute('data-more-right', right)
}

/** Keeps the strip's edge marks current on scroll and whenever it or its items change size. */
export function useScrollEdges(ref: RefObject<HTMLElement | null>): void {
  useEffect(() => {
    const el = ref.current
    if (!el) return
    const update = () => markScrollEdges(el)
    update()
    el.addEventListener('scroll', update, { passive: true })
    // The items arrive after the first paint (cards load, tabs appear), so watch them as well as the strip.
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(update)
    const observeAll = () => {
      if (!ro) return
      ro.disconnect()
      ro.observe(el)
      for (const child of Array.from(el.children)) ro.observe(child)
    }
    observeAll()
    const mo =
      typeof MutationObserver === 'undefined'
        ? null
        : new MutationObserver(() => {
            observeAll()
            update()
          })
    mo?.observe(el, { childList: true })
    return () => {
      el.removeEventListener('scroll', update)
      ro?.disconnect()
      mo?.disconnect()
      el.removeAttribute('data-more-left')
      el.removeAttribute('data-more-right')
    }
  }, [ref])
}

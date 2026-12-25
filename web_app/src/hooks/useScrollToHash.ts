import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'

/** Smooth scroll unless the reader prefers reduced motion (#5277). */
export function scrollBehavior(): ScrollBehavior {
  if (typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    return 'auto'
  }
  return 'smooth'
}

/** Glide to `#search` when it exists on the current page; returns true if scrolled (#5277). */
export function scrollToSearch(): boolean {
  if (typeof document === 'undefined') return false
  const el = document.getElementById('search')
  if (!el) return false
  el.scrollIntoView({ block: 'start', behavior: scrollBehavior() })
  return true
}

/**
 * #3399: scroll to the section named by the URL's hash (`#summary`, `#transcript`, `#search`) once it is on the page.
 * Re-runs when `ready` flips or the hash changes. Respects `prefers-reduced-motion`.
 */
export function useScrollToHash(ready: boolean, tries = 24, everyMs = 250): void {
  const { hash } = useLocation()
  useEffect(() => {
    if (!ready || !hash || hash.length < 2) return
    const id = decodeURIComponent(hash.slice(1))
    let n = 0
    const look = () => {
      const el = document.getElementById(id)
      if (el) {
        el.scrollIntoView({ block: 'start', behavior: scrollBehavior() })
        return true
      }
      return ++n >= tries
    }
    if (look()) return
    const t = setInterval(() => {
      if (look()) clearInterval(t)
    }, everyMs)
    return () => clearInterval(t)
  }, [ready, hash, tries, everyMs])
}

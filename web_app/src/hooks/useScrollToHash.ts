import { useEffect } from 'react'
import { useLocation } from 'react-router-dom'

/**
 * #3399: scroll to the section named by the URL's hash (`#summary`, `#transcript`) once it is on the page. The meeting
 * page loads its sections after the first paint (the transcript last), so this looks for a few seconds, scrolls once,
 * then stops. Re-runs when `ready` flips or the hash changes.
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
        el.scrollIntoView({ block: 'start', behavior: 'smooth' })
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

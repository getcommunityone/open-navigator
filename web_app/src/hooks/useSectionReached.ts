import { useEffect, useState } from 'react'

/** A section counts as reached once its top is in the upper 40% of the window. */
export const sectionReached = (top: number, viewportHeight: number): boolean => top <= viewportHeight * 0.4

/** True while the reader is in the section with this id, so the header can underline its link (#5277). */
export function useSectionReached(id: string, pathname: string): boolean {
  const [reached, setReached] = useState(false)
  useEffect(() => {
    let frame = 0
    const check = () => {
      frame = 0
      const el = document.getElementById(id)
      setReached(Boolean(el) && sectionReached(el!.getBoundingClientRect().top, window.innerHeight))
    }
    const queue = () => {
      if (!frame) frame = window.requestAnimationFrame(check)
    }
    queue()
    window.addEventListener('scroll', queue, { passive: true })
    window.addEventListener('resize', queue)
    return () => {
      if (frame) window.cancelAnimationFrame(frame)
      window.removeEventListener('scroll', queue)
      window.removeEventListener('resize', queue)
    }
  }, [id, pathname])
  return reached
}

/** The home page's sections under the feed, in page order: the header's menu scrolls to these and lights the one being read. */
export const HOME_SECTIONS = ['how-it-works', 'search'] as const
/** A header menu item: the feed, the two pages beside it, and home's sections. */
export type HomeSection = 'feed' | 'reels' | 'town' | 'maps' | (typeof HOME_SECTIONS)[number]

/** The last home section reached, or null above the first one. */
export function useCurrentSection(pathname: string): HomeSection | null {
  const [current, setCurrent] = useState<HomeSection | null>(null)
  useEffect(() => {
    let frame = 0
    const check = () => {
      frame = 0
      let found: HomeSection | null = null
      // At the very bottom a short last section can't climb any higher: seeing it there counts.
      const atEnd = window.scrollY > 0 && window.scrollY + window.innerHeight >= document.documentElement.scrollHeight - 4
      for (const id of HOME_SECTIONS) {
        const el = document.getElementById(id)
        if (!el) continue
        const { top } = el.getBoundingClientRect()
        if (sectionReached(top, window.innerHeight) || (atEnd && top < window.innerHeight)) found = id
      }
      setCurrent(found)
    }
    const queue = () => {
      if (!frame) frame = window.requestAnimationFrame(check)
    }
    queue()
    // Sections load late and move without a scroll.
    const timer = window.setInterval(queue, 500)
    window.addEventListener('scroll', queue, { passive: true })
    window.addEventListener('resize', queue)
    return () => {
      window.clearInterval(timer)
      if (frame) window.cancelAnimationFrame(frame)
      window.removeEventListener('scroll', queue)
      window.removeEventListener('resize', queue)
    }
  }, [pathname])
  return current
}

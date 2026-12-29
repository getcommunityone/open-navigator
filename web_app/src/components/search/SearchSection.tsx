// Search at the end of a page (#5277): the same search as before (`pages/UnifiedSearch`), loaded only when the reader
// gets near it, or when the address asks for it (#search, or a search already in the query). With `boxOnly` it shows
// only the search box and its filters until the reader searches, so the page it ends stays short (owner, 2026-12-25).
import { lazy, Suspense, useEffect, useRef, useState } from 'react'
import { useLocation, useNavigationType } from 'react-router-dom'
import { PLACE_PICK_STATE } from '../../hooks/usePlacePick'
import { asksForSearch, jumpToSection, SEARCH_HASH, SEARCH_SECTION_ID, searchScopeLabel, type SearchPlace } from '../../utils/searchSection'
import { holdingAt } from '../../utils/scrollMemory'
import LazyRouteBoundary from '../LazyRouteBoundary'
import PanelSkeleton from '../loading/PanelSkeleton'

const UnifiedSearch = lazy(() => import('../../pages/UnifiedSearch'))

/** A section that is on screen before the reader has scrolled (a page still loading is short) waits this long to load. */
const UNSCROLLED_WAIT_MS = 3000

/** Moves to the section when the address says `#search` or the header's Search is pressed. */
function useJumpToSearch(ref: React.RefObject<HTMLElement | null>): void {
  const { hash, state } = useLocation()
  const marks = (state ?? {}) as { searchJump?: number; searchOwn?: boolean; [PLACE_PICK_STATE]?: number }
  const { searchJump, searchOwn } = marks
  const picked = marks[PLACE_PICK_STATE]
  const navType = useNavigationType()
  const before = useRef<{ hash: string; jump?: number } | null>(null)
  useEffect(() => {
    const last = before.current
    before.current = { hash, jump: searchJump }
    // Back, Forward and a reload: ScrollToTop puts the reader where they were (#5496). That covers Back from a result
    // to this page too, where the section is drawn for the first time and a place in it is being held.
    if ((last && navType === 'POP') || holdingAt() != null) return
    if (hash !== SEARCH_HASH || searchOwn) return
    // A place picked in the header remounts the page; that is no request to move.
    const wanted = last
      ? last.hash !== hash || (searchJump != null && last.jump !== searchJump)
      : searchJump != null || picked == null
    if (!wanted) return
    jumpToSection(ref.current)
    if (searchJump != null) ref.current?.focus({ preventScroll: true })
  }, [hash, searchJump, searchOwn, picked, navType, ref])
}

/** True once the section should load its search. It stays true. */
function useWanted(ref: React.RefObject<HTMLElement | null>, asked: boolean): [boolean, () => void] {
  const [wanted, setWanted] = useState(asked)
  useEffect(() => {
    if (asked) setWanted(true)
  }, [asked])
  useEffect(() => {
    const el = ref.current
    if (wanted || !el || typeof IntersectionObserver === 'undefined') return
    let timer: number | undefined
    const observer = new IntersectionObserver(
      ([entry]) => {
        window.clearTimeout(timer)
        if (!entry?.isIntersecting) return
        if (window.scrollY > 0) setWanted(true)
        else timer = window.setTimeout(() => setWanted(true), UNSCROLLED_WAIT_MS)
      },
      { rootMargin: '200px 0px' },
    )
    observer.observe(el)
    return () => {
      window.clearTimeout(timer)
      observer.disconnect()
    }
  }, [wanted, ref])
  return [wanted, () => setWanted(true)]
}

export default function SearchSection({ place, boxOnly = false }: { place?: SearchPlace; boxOnly?: boolean }) {
  const ref = useRef<HTMLElement>(null)
  const { hash, search } = useLocation()
  const [wanted, open] = useWanted(ref, hash === SEARCH_HASH || asksForSearch(search))
  const short = boxOnly && !asksForSearch(search)
  useJumpToSearch(ref)
  const params = new URLSearchParams(search)
  const label = place?.label ?? searchScopeLabel(params.get('state') ?? '', params.get('city') ?? '')
  const placeholder = (
    <>
      <h2 id="search-heading" className="mb-3 text-2xl font-bold text-gray-900">
        Search · {label}
      </h2>
      {wanted ? (
        <PanelSkeleton what="the search" minHeight={240} />
      ) : (
        <button type="button" onClick={open} className="min-h-[44px] rounded-lg bg-[#0f766e] px-5 font-semibold text-white">
          Open search
        </button>
      )}
    </>
  )
  return (
    <section
      ref={ref}
      id={SEARCH_SECTION_ID}
      tabIndex={-1}
      aria-labelledby="search-heading"
      data-testid="search-section"
      className="mt-10 border-t-2 border-gray-900 pt-5 focus:outline-none"
      // A screen tall, so its top can reach the top of the window even before there are results.
      style={{ scrollMarginTop: 'var(--site-header-h, 0px)', minHeight: short ? undefined : 'calc(100dvh - var(--site-header-h, 0px))' }}
    >
      {wanted ? (
        <LazyRouteBoundary name="Search">
          <Suspense fallback={placeholder}>
            <UnifiedSearch section={{ place, quiet: boxOnly }} />
          </Suspense>
        </LazyRouteBoundary>
      ) : (
        placeholder
      )}
    </section>
  )
}

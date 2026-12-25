import { contentStillBelow, noteColumnMutation, useColumnFit } from './useColumnFit'
import { Fragment, useEffect, useRef, useState, type ReactNode } from 'react'

/** The line's own height, plus the column's row gap, so showing it does not look like new overflow (#4084). */
function moreBelowLineBox(el: HTMLElement): number {
  const line = el.querySelector<HTMLElement>(':scope > .stance-more-below')
  if (!line) return 0
  const gap = Number.parseFloat(getComputedStyle(el).rowGap)
  return line.offsetHeight + (Number.isFinite(gap) ? gap : 0)
}

/** A column that can still scroll says so (#1678). The line sticks to the bottom of that column. */
function ColumnMoreBelow({ el, revision }: { el: HTMLDivElement | null; revision: string }) {
  const [on, setOn] = useState(false)
  useEffect(() => {
    if (!el) return
    const check = () => setOn(contentStillBelow(el.scrollHeight, el.clientHeight, el.scrollTop, moreBelowLineBox(el)))
    check()
    const frame = requestAnimationFrame(check)
    el.addEventListener('scroll', check, { passive: true })
    const ro = typeof ResizeObserver === 'undefined' ? null : new ResizeObserver(check)
    ro?.observe(el)
    // The line is rendered inside this column. Its own insert or removal must not schedule another check (#4084).
    const mo = typeof MutationObserver === 'undefined' ? null : new MutationObserver((records) => noteColumnMutation(records, check))
    mo?.observe(el, { childList: true, subtree: true })
    return () => {
      cancelAnimationFrame(frame)
      el.removeEventListener('scroll', check)
      ro?.disconnect()
      mo?.disconnect()
    }
  }, [el, revision])
  if (!on) return null
  return <p className="stance-more-below">More below</p>
}
import { Link } from 'react-router-dom'
import { useMediaQuery } from '../../hooks/useMediaQuery'
import { useAllScreens, useScreenActive } from './ActiveScreen'
import { useScreenFit } from './useScreenFit'
import { MapCardSlotProvider } from './MapCardSlot'
import KineticText from './KineticText'
import ScreenNav from './ScreenNav'

interface Props {
  /** The screen's id (`data-screen`, the heading's id, `?screen=`). */
  id: string
  /** 0-based position (`data-panel`, what the scroller counts). */
  index: number
  /** Only for a story that has no ActiveScreenContext; otherwise the screen asks the store whether it is the one in view. */
  active?: boolean
  /** The screen's short word ("Overview", "Who spoke"). */
  eyebrow: string
  /** The line above the word ("For context · source: …"), when the screen has one. */
  kicker?: ReactNode
  headline: string
  /** The headline is a place holder while the screen's counts load (#2125): a skeleton of its final height, the words for screen readers only. */
  headlineLoading?: boolean
  context: ReactNode
  /** Under the headline and context, before the nav (a question, a broaden button, a statement). */
  children?: ReactNode
  nextLabel: string | null
  onNext: () => void
  onPrev?: () => void
  /** The screen's own primary action in Next's spot (see ScreenNav). */
  navPrimary?: ReactNode
  /** The screen's small box strip (#1415), always shown first in the figure column so a flight lands on boxes. */
  boxes?: ReactNode
  /** The figure column. */
  right: ReactNode
  /** On a phone, show `right` before `boxes` (#1698): the figure is what the screen is for, and the fit keeps the first block.
   *  The line under the headline then waits behind "More on this screen" with the screen's other extras (#1724): on a phone
   *  it took the room the figure needs. What a reader needs on landing has to be in the headline and the figure's key
   *  (on the Over time screen: the headline counts the sites listed with no earlier date, and the key shows their mark). */
  figureFirst?: boolean
  /** Phones (#1380): the Overview drops its boxed word and fills the screen with the map; the headline stays for screen readers. */
  glance?: boolean
  /** The same records on /data-centers (#1696): the screen's name and the link to its section, keeping the place. */
  record?: { to: string; name: string } | null
}

/**
 * One screen of a data story (#1224): the big word, the card, the headline and its line of context, the inline Back/Next and
 * the figure beside them. The markup and hooks (`.stance-panel`, `.stance-word`, `.stance-card`, `.stance-head`,
 * `.stance-right`, `.stance-nav`) are the ones `useActs` and stance.css animate, so every story's screens move alike. Shared
 * by the Data Center Story (StoryScreenView) and the topic stories.
 */
export default function StoryScreenFrame(props: Props) {
  const phone = useMediaQuery('(max-width: 767px)')
  const active = useScreenActive(props.id, props.active ?? false)
  const p = { ...props, active }
  const leftRef = useRef<HTMLDivElement>(null)
  const rightRef = useRef<HTMLDivElement>(null)
  const [leftEl, setLeftEl] = useState<HTMLDivElement | null>(null)
  const [rightEl, setRightEl] = useState<HTMLDivElement | null>(null)
  useEffect(() => {
    setLeftEl(leftRef.current)
    setRightEl(rightRef.current)
  })
  // The place for the map's hover card, in the text column (#1768); a phone has no card and one column.
  const [cardSlot, setCardSlot] = useState<HTMLDivElement | null>(null)
  const nextRef = useRef<HTMLButtonElement>(null)
  const sectionRef = useRef<HTMLElement>(null)
  // On a phone the screen fits above the bottom bar (#1290): what doesn't fit waits behind "More".
  const [more, setMore] = useState(false)
  // #5254: on a topic site's page a screen is as tall as what is in it, so nothing is fitted or folded.
  const open = useAllScreens()
  const hasMore = useScreenFit(sectionRef, rightRef, p.active, more || open || !!p.glance)
  // On a short desktop window the text column folds its lowest blocks behind the same control (#1940).
  const columnMore = useColumnFit(leftRef, p.active, more || open || !!p.glance, p.children)
  // The figure column too, so it never scrolls inside a page that already scrolls (#5281).
  const figureMore = useColumnFit(rightRef, p.active, more || open || !!p.glance, p.right, true)
  useEffect(() => {
    if (!p.active) setMore(false)
  }, [p.active])

  // A column taller than its frame scrolls on its own: Lenis must leave wheel and touch over it alone, but only then.
  useEffect(() => {
    const els = [leftRef.current, rightRef.current].filter((e): e is HTMLDivElement => e != null)
    const mark = () => els.forEach((e) => e.toggleAttribute('data-lenis-prevent', e.scrollHeight > e.clientHeight + 1))
    mark()
    if (typeof ResizeObserver === 'undefined') return
    const ro = new ResizeObserver(mark)
    els.forEach((e) => ro.observe(e))
    return () => ro.disconnect()
    // Re-marked by the observer as the columns resize; only the headline and figure changing can add content.
  }, [p.headline, p.right])

  return (
    <section
      ref={sectionRef}
      data-fit-more={more ? '' : undefined}
      className={`stance-panel stance-act${p.glance ? ' stance-panel--glance' : ''}`}
      data-panel={p.index}
      data-screen={p.id}
      data-live={p.active ? '' : undefined}
      aria-labelledby={`story-h-${p.id}`}
      aria-roledescription="screen"
      tabIndex={-1}
    >
      <span className="stance-word" aria-hidden="true">
        {p.eyebrow}
      </span>
      <div className="stance-grid">
        <div className="stance-left" ref={leftRef}>
          <div className="stance-card">
            {p.kicker && <p className="stance-card-eyebrow">{p.kicker}</p>}
            <p className="stance-card-title">{p.eyebrow}</p>
          </div>
          <div className="stance-head">
            <h2 className="stance-headline" id={`story-h-${p.id}`} data-loading={p.headlineLoading ? '' : undefined}>
              {p.headlineLoading ? (
                <>
                  <span className="sr-only">{p.headline}</span>
                  <span className="stance-headline-skel" aria-hidden="true" />
                </>
              ) : (
                <KineticText text={p.headline} />
              )}
            </h2>
            {/* #3687: while the headline loads, the figure beside it has the page's one loading line; this only holds its room. */}
            {!(p.figureFirst && phone) && <p className="stance-lede">{p.headlineLoading ? null : p.context}</p>}
          </div>
          {/* Outside the head, the phone fit treats it as an extra: hidden until "More on this screen" (#1724). */}
          {p.figureFirst && phone && <p className="stance-lede stance-lede--more">{p.headlineLoading ? null : p.context}</p>}
          {p.children}
          {p.record && (
            <p className="stance-note stance-record-link">
              <Link to={p.record.to} data-testid="record-link">
                {p.record.name}: every record <span aria-hidden="true">→</span>
              </Link>
            </p>
          )}
          {!phone && (
            <button type="button" className="folio-link-btn stance-left-more" data-on={columnMore || figureMore || more ? '' : undefined} aria-expanded={more} onClick={() => setMore((m) => !m)}>
              {more ? 'Less' : 'More on this screen'} {more ? '↑' : '↓'}
            </button>
          )}
          <ScreenNav ref={nextRef} nextLabel={p.nextLabel} onNext={p.onNext} onPrev={p.onPrev} primary={p.navPrimary} />
          <ColumnMoreBelow el={leftEl} revision={p.headline} />
        </div>
        <MapCardSlotProvider value={phone ? null : cardSlot}>
        <div className="stance-right" ref={rightRef}>
          {/* Keyed, so crossing the phone width reorders the two blocks and never remounts them (a remount would reset the
              timeline's year and playback, review of #1703). */}
          {p.figureFirst && phone
            ? [<Fragment key="right">{p.right}</Fragment>, <Fragment key="boxes">{p.boxes}</Fragment>]
            : [<Fragment key="boxes">{p.boxes}</Fragment>, <Fragment key="right">{p.right}</Fragment>]}
          {(hasMore || more) && (
            <button type="button" className="folio-link-btn stance-screen-more" aria-expanded={more} onClick={() => setMore((m) => !m)}>
              {more ? 'Less' : 'More on this screen'} {more ? '↑' : '↓'}
            </button>
          )}
          <ColumnMoreBelow el={rightEl} revision={p.headline} />
        </div>
        </MapCardSlotProvider>
        {/* Last in the grid, so Tab reaches the card right after the map and Shift+Tab from it lands on the map (#1768). CSS
            places it at the lower left of the text column; it takes no grid cell. */}
        <div className="stance-card-slot" ref={setCardSlot} />
      </div>
    </section>
  )
}

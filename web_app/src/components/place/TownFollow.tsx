import { useEffect, useRef } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { fetchEditionList } from '../../api/editions'
import NewsletterSignup from '../NewsletterSignup'
import { GET_WEEKLY_HASH } from './townWeekly'
import type { PlaceIdentity } from '../../api/places'
import { SUBSCRIPTIONS_PATH } from '../../utils/headerPlace'
import { weekLabel } from '../../pages/ThisWeek'

/**
 * What a town page ends in when its action is to get the town's weekly email (#4204, #4251): one field and one press for a
 * signed-out reader, the one-press follow for a signed-in one. `weekly` (a town with an edition) also links to the latest
 * and past editions.
 */
export default function TownFollow({ place, kind }: { place: PlaceIdentity; kind: 'weekly' | 'follow' }) {
  const weekly = `/this-week/${encodeURIComponent(place.jurisdiction_id)}`
  const { hash, key } = useLocation()
  const ref = useRef<HTMLElement | null>(null)
  // The reader pressed "Get weekly updates" to get here, so the box opens at its next step.
  const asked = hash === GET_WEEKLY_HASH
  const editions = useQuery({
    queryKey: ['editions', 'list', place.jurisdiction_id],
    queryFn: () => fetchEditionList({ jurisdictionId: place.jurisdiction_id }),
    enabled: kind === 'weekly',
    staleTime: 10 * 60_000,
  })
  const recentWeeks = kind === 'weekly' ? (editions.data?.editions ?? []).slice(0, 6) : []
  // Arriving from "Get Our Town Weekly" (on any town page) brings the box into view, each time it is pressed.
  useEffect(() => {
    const el = ref.current
    if (hash !== GET_WEEKLY_HASH || !el) return
    const show = () => el.scrollIntoView({ block: 'center' })
    show()
    el.focus({ preventScroll: true })
    if (typeof ResizeObserver === 'undefined') return
    // The stories above load after this and push the box down, so it is kept in view for a moment, until the reader moves.
    const ro = new ResizeObserver(show)
    const stop = () => ro.disconnect()
    ro.observe(document.body)
    const timer = window.setTimeout(stop, 8000)
    const moves = ['wheel', 'touchstart', 'keydown', 'pointerdown'] as const
    moves.forEach((m) => window.addEventListener(m, stop, { passive: true, once: true }))
    return () => {
      stop()
      window.clearTimeout(timer)
      moves.forEach((m) => window.removeEventListener(m, stop))
    }
  }, [hash, key])
  return (
    <section ref={ref} tabIndex={-1} className="mt-12 scroll-mt-24 border-t-2 border-gray-900 pt-6 focus:outline-none" aria-labelledby="town-follow-heading" data-testid={`town-${kind}`}>
      <h2 id="town-follow-heading" className="mb-1 text-2xl font-bold text-gray-900">
        What&apos;s happening in {place.name}?
      </h2>
      <p className="mb-4 text-gray-700">Get the week&apos;s most important local decisions, upcoming meetings and community news every Monday.</p>
      <NewsletterSignup key={asked ? 'asked' : 'box'} asked={asked} jurisdictionId={place.jurisdiction_id} placeName={place.name} showEditionLink={false} />
      {/* Moved here from the masthead, so the masthead has one subscribe action (release review 2026-12-18). */}
      <p className="mt-3 text-sm text-gray-700" data-testid="town-follow-alerts">
        Alerts on a topic instead?{' '}
        <Link to={SUBSCRIPTIONS_PATH} className="inline-flex min-h-[24px] items-center font-semibold text-teal-800 underline">
          Set up alerts
        </Link>
      </p>
      {kind === 'weekly' && (
        <div className="mt-5 border-t border-gray-300 pt-4" data-testid="town-weekly-issues">
          <p className="flex flex-wrap items-baseline gap-x-6 gap-y-2 text-sm font-semibold">
            <Link to={weekly} className="text-teal-800 underline">
              View this week&apos;s edition
            </Link>
            <Link to={`${weekly}/archive`} className="text-teal-800 underline">
              View previous editions
            </Link>
          </p>
          {recentWeeks.length > 0 && (
            // Not on a phone (#5595): "View previous editions" opens the same list, and the page is long enough.
            <div className="mt-3 max-sm:hidden">
              <p className="mb-2 text-xs font-bold tracking-wider text-gray-600">
                Recent &amp; prior weekly issues
              </p>
              <ul className="grid gap-1.5 sm:grid-cols-2 lg:grid-cols-3" data-testid="town-prior-issues">
                {recentWeeks.map((w, idx) => (
                  <li key={w.week_start} className="text-sm">
                    <Link
                      to={`${weekly}/${w.week_start}`}
                      className="font-semibold text-teal-800 hover:underline"
                    >
                      {weekLabel(w.week_start)}
                    </Link>
                    <span className="ml-1.5 text-xs text-gray-600">
                      {idx === 0
                        ? 'Latest'
                        : w.is_quiet
                          ? 'no meetings'
                          : `${w.meeting_count.toLocaleString()} ${w.meeting_count === 1 ? 'meeting' : 'meetings'}`}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </section>
  )
}

// The one line under a town's photo (#5542, from the prototype of 2026-12-28): what the weekly email is and the button that opens
// its box on the front page. It is on every town tab, and is the page's one subscribe action (#5342).
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { EnvelopeIcon } from '@heroicons/react/24/outline'
import type { PlaceIdentity } from '../../api/places'
import { FOLLOW_UPDATES_LABEL } from '../../utils/newsletter'
import { GET_WEEKLY_HASH } from './townWeekly'

export default function WeeklyStrip({ place, children }: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  /** The quieter actions beside it: Make this my town, Save. */
  children?: ReactNode
}) {
  // On a phone the actions take two rows under the words: this button, Save and the map, then the rest.
  return (
    <div className="flex flex-wrap items-center gap-x-3 max-sm:gap-x-2 max-sm:px-3 gap-y-2 rounded-b-md border border-t-0 border-teal-200 bg-[#ecfdf5] px-4 py-3" data-testid="town-weekly-strip">
      <p className="m-0 min-w-[8rem] flex-1 text-[15px] leading-snug max-sm:-order-4 max-sm:w-full max-sm:flex-none text-gray-900">
        <strong>One email a week</strong> about {place.name}.
      </p>
      <Link
        to={`/jurisdiction/${encodeURIComponent(place.jurisdiction_id)}${GET_WEEKLY_HASH}`}
        data-testid="town-masthead-follow"
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#0f766e] px-4 text-sm font-semibold text-white hover:bg-[#115e59] sm:order-last max-sm:-order-3"
      >
        <EnvelopeIcon className="h-4 w-4" aria-hidden="true" /> {FOLLOW_UPDATES_LABEL}
      </Link>
      <div className="flex flex-wrap items-center gap-2 max-sm:contents" data-testid="town-actions">{children}</div>
    </div>
  )
}

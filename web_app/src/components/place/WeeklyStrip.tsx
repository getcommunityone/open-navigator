// The one line under a town's photo (#5542, from the prototype of 2026-12-28): what the weekly email is and the button that opens
// its box on the front page. It is on every town tab, and is the page's one subscribe action (#5342). Beside it is Make this my
// town; every other action is in one menu (#5790).
import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { EnvelopeIcon } from '@heroicons/react/24/outline'
import type { PlaceIdentity } from '../../api/places'
import { FOLLOW_UPDATES_LABEL } from '../../utils/newsletter'
import { GET_WEEKLY_HASH } from './townWeekly'

export default function WeeklyStrip({ place, own, menu }: {
  place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>
  /** Make this my town, on a town that isn't the reader's. */
  own?: ReactNode
  /** The menu of the quieter actions. */
  menu?: ReactNode
}) {
  // On a phone the menu is beside the words, and the two buttons share the row under them.
  return (
    <div className="flex flex-wrap items-center gap-x-3 gap-y-1 rounded-b-md border border-t-0 border-teal-200 bg-[#ecfdf5] px-4 py-3 max-sm:gap-x-2 max-sm:px-3 max-sm:pb-2 max-sm:pt-1" data-testid="town-weekly-strip">
      <p className="m-0 min-w-[8rem] flex-1 text-[15px] leading-snug text-gray-900 max-sm:basis-[calc(100%-52px)]">
        <strong>One email a week</strong> about {place.name}.
      </p>
      {own}
      <Link
        to={`/jurisdiction/${encodeURIComponent(place.jurisdiction_id)}${GET_WEEKLY_HASH}`}
        data-testid="town-masthead-follow"
        className="inline-flex min-h-[44px] items-center gap-1.5 rounded-lg bg-[#0f766e] px-4 text-sm font-semibold text-white hover:bg-[#115e59] max-sm:order-2 max-sm:px-3"
      >
        <EnvelopeIcon className="h-4 w-4 max-sm:hidden" aria-hidden="true" /> {FOLLOW_UPDATES_LABEL}
      </Link>
      {menu}
    </div>
  )
}

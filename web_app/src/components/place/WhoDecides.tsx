// "Who decides in Tuscaloosa" on a town's front page (#5595): the first current members of its main body, everyone drawn the
// same way and in the record's order, with no score. The count is the Government tab's own: the same cards, from the same request.
import { useQuery } from '@tanstack/react-query'
import { ChevronRight } from 'lucide-react'
import { Link } from 'react-router-dom'
import { bodiesQuery } from '../../api/governingBodies'
import type { PlaceIdentity } from '../../api/places'
import { governedBy, memberCards, MEMBERS_BASIS, unsettledMayorNote, type JurisdictionBodies, type MemberCard } from '../../lib/governingBodies'
import { townPath } from '../../utils/townPaths'
import { Face } from '../bodies/MemberCards'
import HowCalculated from '../stance/HowCalculated'

const SHOWN = 4

function Member({ card }: { card: MemberCard }) {
  const inside = (
    <>
      <Face card={card} />
      <span className="min-w-0">
        <span className="block break-words font-bold leading-snug text-gray-900 group-hover:underline">{card.name}</span>
        <span className="mt-0.5 block text-sm leading-snug text-gray-600">{card.line}</span>
      </span>
    </>
  )
  const box = 'flex h-full flex-col items-start gap-3 rounded-xl border border-gray-200 bg-white p-4 text-inherit no-underline'
  return (
    <li data-testid="who-decides-member">
      {card.person_id ? <Link to={`/person/${encodeURIComponent(card.person_id)}`} className={`${box} group transition-shadow hover:shadow-md`}>{inside}</Link> : <div className={box}>{inside}</div>}
    </li>
  )
}

/** The drawing, apart from its requests, so it is tested without one. `place`: the town whose page it is on. */
export function WhoDecidesView({ place, data }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'>; data: JurisdictionBodies | undefined }) {
  const cards = data ? memberCards(data.bodies) : []
  const main = data?.bodies.find((b) => b.is_primary)
  const mayors = unsettledMayorNote(main)
  if (!data || !main || (cards.length === 0 && !mayors)) return null
  // Many places have only their mayor on file: that is not the whole council, and the section says so.
  const onlyMayor = main.members.filter((m) => m.is_current).every((m) => m.role === 'mayor')
  const own = data.jurisdiction_id === place.jurisdiction_id
  return (
    <section className="mt-10 border-t-2 border-gray-900 pt-5" aria-labelledby="who-decides" data-testid="who-decides">
      <h2 id="who-decides" className="m-0 text-xl font-bold text-gray-900">
        Who decides in {place.name} <HowCalculated caption={{ basis: MEMBERS_BASIS }} />
      </h2>
      <p className="m-0 mt-0.5 text-sm text-gray-600">{own ? main.body_name : `${data.jurisdiction_name} ${main.body_name}, which governs ${place.name}`}</p>
      {mayors && <p className="m-0 mt-2 text-[15px] text-gray-800">{mayors}</p>}
      {onlyMayor && <p className="m-0 mt-2 text-[15px] text-gray-800">We don’t have the members of the {main.body_name} on file yet.</p>}
      {cards.length > 0 && (
        <ul className="m-0 mt-3 grid list-none grid-cols-2 gap-3 p-0 lg:grid-cols-4">
          {cards.slice(0, SHOWN).map((c) => <Member key={c.key} card={c} />)}
        </ul>
      )}
      <Link to={townPath(place.jurisdiction_id, 'government')} className="mt-1 inline-flex min-h-[44px] items-center gap-1 font-semibold text-teal-800 hover:underline">
        {cards.length > SHOWN ? `Show all ${cards.length}` : 'More about them'}
        <ChevronRight size={16} aria-hidden="true" />
      </Link>
    </section>
  )
}

export default function WhoDecides({ place }: { place: Pick<PlaceIdentity, 'jurisdiction_id' | 'name'> }) {
  const own = useQuery(bodiesQuery(place.jurisdiction_id))
  // A community with no government of its own is run by another place, which the same route names (#2762).
  const governing = own.data ? governedBy(own.data) : null
  const other = useQuery(bodiesQuery(governing?.governingId ?? ''))
  return <WhoDecidesView place={place} data={governing ? other.data : own.data} />
}

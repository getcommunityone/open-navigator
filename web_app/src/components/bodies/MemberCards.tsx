import { useState } from 'react'
import { Link } from 'react-router-dom'
import { initials, memberCards, speakingLine, unsettledMayorNote, type JurisdictionBodies, type MemberCard } from '../../lib/governingBodies'
import HowCalculated from '../stance/HowCalculated'

/** A photo from the official's own government site; initials when there is none or it won't load. */
export function Face({ card }: { card: MemberCard }) {
  const [broken, setBroken] = useState(false)
  if (card.photo_url && !broken) {
    return (
      <img
        src={card.photo_url}
        alt=""
        loading="lazy"
        referrerPolicy="no-referrer"
        onError={() => setBroken(true)}
        className="h-20 w-20 flex-none rounded-full object-cover object-top ring-1 ring-gray-200"
      />
    )
  }
  return (
    <span aria-hidden="true" className="flex h-20 w-20 flex-none items-center justify-center rounded-full bg-teal-50 text-xl font-bold text-teal-800 ring-1 ring-teal-100">
      {initials(card.name)}
    </span>
  )
}

/**
 * The main body's current members as cards (#4398): photo, name, role and district, the place's other bodies they sit
 * on, and the start of their biography. Officials are public; only what we hold is shown, and a missing photo or
 * biography is simply left out.
 */
export default function MemberCards({ data }: { data: JurisdictionBodies }) {
  const cards = memberCards(data.bodies)
  const main = data.bodies.find((b) => b.is_primary)
  const mayors = unsettledMayorNote(main)
  if (!main || (cards.length === 0 && !mayors)) return null
  return (
    <section aria-labelledby="member-cards-heading" className="mb-8" data-testid="member-cards">
      <h2 id="member-cards-heading" className="text-xl font-bold text-gray-900">
        {data.jurisdiction_name} {main.body_name}
      </h2>
      {mayors && <p className="mt-1 text-sm text-gray-700">{mayors}</p>}
      <ul className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {cards.map((c) => (
          <li key={c.key} className="flex gap-4 rounded-lg border border-gray-200 bg-white p-4">
            <Face card={c} />
            <div className="min-w-0 flex-1">
              <p className="font-semibold text-gray-900">
                {c.person_id ? (
                  <Link to={`/person/${encodeURIComponent(c.person_id)}`} className="hover:underline">
                    {c.name}
                  </Link>
                ) : (
                  c.name
                )}
              </p>
              <p className="text-sm text-gray-600">{c.line}</p>
              {(() => {
                const spoke = speakingLine(c)
                if (!spoke) return null
                return (
                  <p className="mt-1 flex items-center gap-1 text-sm text-gray-700" data-testid="member-speaking">
                    <span>{spoke.text}</span>
                    <HowCalculated caption={{ basis: spoke.how }} />
                  </p>
                )
              })()}
              {c.otherBodies.length > 0 && <p className="mt-1 text-sm text-gray-700">Also on {c.otherBodies.join(', ')}</p>}
              {c.biography && (
                <p className="mt-2 line-clamp-3 text-sm text-gray-700" data-testid="member-bio">
                  {c.biography}
                </p>
              )}
              {c.biography && c.person_id && (
                <Link to={`/person/${encodeURIComponent(c.person_id)}`} className="mt-1 inline-block text-sm font-semibold text-teal-800 underline">
                  Read more about {c.name.replace(/,.*$/, '').split(/\s+/)[0]}
                </Link>
              )}
            </div>
          </li>
        ))}
      </ul>
    </section>
  )
}

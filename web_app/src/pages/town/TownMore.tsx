// "More for [town]" (#5248): what every town tab ends with, up to three other tabs this town has.
import { Link, useLocation } from 'react-router-dom'
import type { PlaceIdentity } from '../../api/places'
import { townMore, type TownTab } from '../../utils/townPaths'

export default function TownMore({ place, tabs }: { place: Pick<PlaceIdentity, 'name'>; tabs: TownTab[] }) {
  const { pathname } = useLocation()
  const more = townMore(tabs, pathname)
  if (more.length === 0) return null
  return (
    <nav className="mt-12 border-t-2 border-gray-900 pt-5" aria-labelledby="town-more" data-testid="town-more">
      <h2 id="town-more" className="text-xl font-bold text-gray-900">
        More for {place.name}
      </h2>
      <ul className="mt-3 grid gap-4 sm:grid-cols-3">
        {more.map((t) => (
          <li key={t.key}>
            <Link to={t.to} className="font-semibold text-teal-800 hover:underline">
              {t.label} <span aria-hidden="true">→</span>
            </Link>
            <p className="mt-0.5 text-sm text-gray-700">{t.line}</p>
          </li>
        ))}
      </ul>
    </nav>
  )
}

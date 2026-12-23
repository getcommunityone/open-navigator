import { Link } from 'react-router-dom'
import { BookOpen, Map, MapPin, Search } from 'lucide-react'
import type { NavKey } from '../utils/navActive'
import './PhoneNav.css'

/** Your Town, Topics / Stories, Maps / Explore and Search — matching the desktop top bar on every phone page (#4138, #5143). */
export default function PhoneNav({ carried, exploreHref, searchHref, active }: {
  /** The place in the address, as a query string, carried to every section. */
  carried: string
  /** Maps / Explore (Data Explorer) entry path. */
  exploreHref: string
  /** Search, starting at the place the header names. */
  searchHref: string
  active: NavKey | null
}) {
  const items = [
    { key: 'places', label: 'Your Town', to: `/your-town${carried}`, Icon: MapPin },
    { key: 'stories', label: 'Topics / Stories', to: `/stories${carried}`, Icon: BookOpen },
    { key: 'explore', label: 'Maps / Explore', to: exploreHref, Icon: Map },
    { key: 'search', label: 'Search', to: searchHref, Icon: Search },
  ] as const
  return (
    <nav className="phone-nav" aria-label="Main, at the bottom of the screen" data-testid="phone-nav">
      {items.map(({ key, label, to, Icon }) => (
        <Link
          key={key}
          to={to}
          aria-current={active === key ? 'page' : undefined}
        >
          <Icon size={20} strokeWidth={1.9} aria-hidden="true" />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  )
}

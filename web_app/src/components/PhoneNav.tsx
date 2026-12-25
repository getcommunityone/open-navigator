import { Link } from 'react-router-dom'
import { Globe, MapPin, Search } from 'lucide-react'
import { scrollToSearch } from '../hooks/useScrollToHash'
import type { NavKey } from '../utils/navActive'
import { NATIONAL_HREF } from '../utils/headerPlace'
import './PhoneNav.css'

/** Your Town, National and Search: the header's switch and its one link, on every phone page (#4138, #5205). */
export default function PhoneNav({ carried, searchHref, active }: {
  /** The place in the address, as a query string, carried to every section. */
  carried: string
  /** Search, starting at the place the header names. */
  searchHref: string
  active: NavKey | null
}) {
  const items = [
    { key: 'places', label: 'Your Town', to: `/your-town${carried}`, Icon: MapPin },
    { key: 'stories', label: 'National', to: NATIONAL_HREF, Icon: Globe },
    { key: 'search', label: 'Search', to: searchHref, Icon: Search },
  ] as const
  return (
    <nav className="phone-nav" aria-label="Main, at the bottom of the screen" data-testid="phone-nav">
      {items.map(({ key, label, to, Icon }) => (
        <Link
          key={key}
          to={to}
          aria-current={active === key ? 'page' : undefined}
          onClick={
            key === 'search'
              ? (e) => {
                  if (scrollToSearch()) e.preventDefault()
                }
              : undefined
          }
        >
          <Icon size={20} strokeWidth={1.9} aria-hidden="true" />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  )
}

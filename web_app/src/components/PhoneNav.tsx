import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { BookOpen, House, MapPin, Search } from 'lucide-react'
import type { NavKey } from '../utils/navActive'
import './PhoneNav.css'

/** Home, Your Town, Data Stories and Search, one tap away on every phone page (#4138). */
export default function PhoneNav({ homeHref, onHome, carried, searchHref, active }: {
  homeHref: string
  /** The header mark's own click, so the bar's Home does the same: keep the place and go to the top. */
  onHome: () => void
  /** The place in the address, as a query string, carried to every section. */
  carried: string
  /** Search, starting at the place the header names. */
  searchHref: string
  active: NavKey | null
}) {
  const items = [
    { key: 'home', label: 'Home', to: homeHref, Icon: House },
    { key: 'places', label: 'Your Town', to: `/your-town${carried}`, Icon: MapPin },
    { key: 'stories', label: 'Data Stories', to: `/stories${carried}`, Icon: BookOpen },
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
            key === 'home'
              ? (e: MouseEvent<HTMLAnchorElement>) => {
                  if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return
                  e.preventDefault()
                  onHome()
                }
              : undefined
          }
        >
          <Icon size={21} strokeWidth={1.9} aria-hidden="true" />
          {label}
        </Link>
      ))}
    </nav>
  )
}

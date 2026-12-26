import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { Clapperboard, Map, MapPin, Newspaper, Search } from 'lucide-react'
import type { HomeSection } from '../hooks/useSectionReached'
import './PhoneNav.css'

/** The header's menu, on every phone page (#4138, #5205). How it works is in the account menu: five fit. */
export default function PhoneNav({ current, href, go }: {
  current: HomeSection | null
  href: (section: HomeSection) => string
  go: (section: HomeSection) => (event: MouseEvent<HTMLAnchorElement>) => void
}) {
  const items = [
    { section: 'feed', label: 'Feed', Icon: Newspaper },
    { section: 'reels', label: 'Reels', Icon: Clapperboard },
    { section: 'town', label: 'Your Town', Icon: MapPin },
    { section: 'maps', label: 'Maps', Icon: Map },
    { section: 'search', label: 'Search', Icon: Search },
  ] as const
  return (
    <nav className="phone-nav" aria-label="Main, at the bottom of the screen" data-testid="phone-nav">
      {items.map(({ section, label, Icon }) => (
        <Link key={section} to={href(section)} onClick={go(section)} aria-current={current === section ? 'page' : undefined}>
          <Icon size={20} strokeWidth={1.9} aria-hidden="true" />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  )
}

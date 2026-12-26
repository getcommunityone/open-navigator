import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { Clapperboard, Map, MapPin, Newspaper } from 'lucide-react'
import type { HomeSection } from '../hooks/useSectionReached'
import './PhoneNav.css'

/** The site's navigation: a bar at the bottom of every page, on desktop and phone (owner, 2026-12-26). */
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
  ] as const
  return (
    <nav className="phone-nav" aria-label="Main" data-testid="phone-nav">
      {items.map(({ section, label, Icon }) => (
        <Link key={section} to={href(section)} onClick={go(section)} aria-current={current === section ? 'page' : undefined}>
          <Icon size={20} strokeWidth={1.9} aria-hidden="true" />
          <span>{label}</span>
        </Link>
      ))}
    </nav>
  )
}

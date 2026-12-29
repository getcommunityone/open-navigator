import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { Clapperboard, House, Map, MapPin } from 'lucide-react'
import type { HomeSection } from '../hooks/useSectionReached'
import type { myTownsLabel } from '../utils/myTowns'
import './PhoneNav.css'

/** The site's navigation: tabs at the top on desktop, a bar at the bottom on a phone (owner, 2026-12-26). */
export default function PhoneNav({ current, href, go, townName }: {
  current: HomeSection | null
  href: (section: HomeSection) => string
  go: (section: HomeSection) => (event: MouseEvent<HTMLAnchorElement>) => void
  /** My Town, or My Towns with two or more (#5524). */
  townName: ReturnType<typeof myTownsLabel>
}) {
  const items = [
    { section: 'feed', label: 'Home', Icon: House },
    { section: 'reels', label: 'Reels', Icon: Clapperboard },
    { section: 'town', label: townName, Icon: MapPin },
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

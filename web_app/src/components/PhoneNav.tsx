import type { MouseEvent } from 'react'
import { Link } from 'react-router-dom'
import { Globe, Info, MapPin, Search } from 'lucide-react'
import type { HomeSection } from '../hooks/useSectionReached'
import './PhoneNav.css'

/** The header's four sections, on every phone page (#4138, #5205): each scrolls home to its section. */
export default function PhoneNav({ current, href, go }: {
  current: HomeSection | null
  href: (section: HomeSection) => string
  go: (section: HomeSection) => (event: MouseEvent<HTMLAnchorElement>) => void
}) {
  const items = [
    { section: 'town', label: 'Your Town', Icon: MapPin },
    { section: 'national', label: 'National', Icon: Globe },
    { section: 'how-it-works', label: 'How it works', Icon: Info },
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

// The page frame shared by the three openai concepts: a lab ribbon, the CommunityOne header with a phone menu, the footer.
import { useEffect, useId, useState, type ReactNode } from 'react'
import { Link, useLocation } from 'react-router-dom'
import './lab.css'
import { scopeQuery, type Scope } from './scope'

const CONCEPTS = [
  { id: 'search', label: 'Search first' },
  { id: 'map', label: 'Map first' },
  { id: 'stories', label: 'Story first' },
] as const

interface Props {
  concept: (typeof CONCEPTS)[number]['id']
  scope: Scope
  title: string
  children: ReactNode
}

export default function Shell({ concept, scope, title, children }: Props) {
  const [open, setOpen] = useState(false)
  const menuId = useId()
  const loc = useLocation()
  useEffect(() => setOpen(false), [loc.pathname, loc.search])
  useEffect(() => {
    document.title = `${title} · CommunityOne design lab`
  }, [title])
  const q = scopeQuery(scope)
  const nav = [
    { href: `/design-lab/openai/search${q}`, label: 'Search', id: 'search' },
    { href: `/design-lab/openai/map${q}`, label: 'Map', id: 'map' },
    { href: `/design-lab/openai/stories${q}`, label: 'Stories', id: 'stories' },
    { href: `/data-explorer/map/us/2024/median_household_income`, label: 'Data', id: 'data' },
    { href: '/about', label: 'About', id: 'about' },
  ]
  return (
    <div className="lab-openai">
      <a href="#main" className="sr-only focus:not-sr-only focus:absolute focus:left-2 focus:top-2 focus:z-50 focus:rounded focus:bg-white focus:p-2">
        Skip to content
      </a>
      <div className="lo-ribbon">
        <div className="lo-wrap flex flex-wrap items-center justify-between gap-x-4 gap-y-1 py-2">
          <p className="m-0">
            Design lab, GPT 6.2 Sol entry. A concept, not the live homepage.
          </p>
          <nav aria-label="Lab concepts" className="flex flex-wrap gap-x-3">
            {CONCEPTS.map((c) => (
              <Link key={c.id} to={`/design-lab/openai/${c.id}${q}`} aria-current={c.id === concept ? 'page' : undefined} className={c.id === concept ? 'font-semibold underline' : 'underline'}>
                {c.label}
              </Link>
            ))}
          </nav>
        </div>
      </div>
      <header className="lo-header">
        <div className="lo-wrap flex h-16 items-center justify-between gap-4">
          <Link to={`/design-lab/openai/${concept}${q}`} className="flex items-center gap-3 no-underline">
            <span className="lo-brand-mark" aria-hidden="true">
              C1
            </span>
            <span className="lo-display text-xl font-bold">CommunityOne</span>
          </Link>
          <nav aria-label="Main" className="hidden items-center gap-1 md:flex">
            {nav.map((n) => (
              <Link key={n.id} to={n.href} className="lo-navlink" aria-current={n.id === concept ? 'page' : undefined}>
                {n.label}
              </Link>
            ))}
            <a href="#take-part" className="lo-btn lo-btn-primary lo-btn-sm ml-2">
              Take part
            </a>
          </nav>
          <div className="lo-phone-only items-center gap-2">
            <a href="#take-part" className="lo-btn lo-btn-primary lo-btn-sm">
              Take part
            </a>
          <button
            type="button"
            className="lo-btn lo-btn-quiet lo-btn-sm"
            aria-expanded={open}
            aria-controls={menuId}
            onClick={() => setOpen((o) => !o)}
          >
            <span aria-hidden="true" className="text-lg leading-none">
              {open ? '×' : '☰'}
            </span>
            Menu
          </button>
          </div>
        </div>
        <nav id={menuId} aria-label="Main" hidden={!open} className="border-t border-stone-200 bg-white md:hidden">
          <ul className="lo-wrap m-0 grid list-none gap-1 py-3">
            {nav.map((n) => (
              <li key={n.id}>
                <Link to={n.href} className="lo-navlink w-full" aria-current={n.id === concept ? 'page' : undefined}>
                  {n.label}
                </Link>
              </li>
            ))}
            <li>
              <a href="#take-part" className="lo-btn lo-btn-primary mt-2 w-full" onClick={() => setOpen(false)}>
                Take part
              </a>
            </li>
          </ul>
        </nav>
      </header>
      <main id="main">{children}</main>
      <footer className="mt-16 border-t border-stone-200 bg-white">
        <div className="lo-wrap grid gap-6 py-10 text-sm text-stone-600 md:grid-cols-3">
          <div>
            <p className="lo-display m-0 text-lg font-bold text-stone-900">CommunityOne</p>
            <p className="mt-2">What your local government is deciding, from the public record.</p>
          </div>
          <div>
            <p className="lo-eyebrow m-0">Where the numbers come from</p>
            <p className="mt-2">
              Meeting recordings and transcripts, decision records and official agendas, and the U.S. Census Bureau’s American
              Community Survey. Stance colors are an AI reading of public comment, and each map says so.
            </p>
          </div>
          <div>
            <p className="lo-eyebrow m-0">Privacy</p>
            <p className="mt-2">
              An address you type is used once to find your area and is not stored. Residents who spoke appear by first name and
              last initial only.
            </p>
          </div>
        </div>
      </footer>
    </div>
  )
}

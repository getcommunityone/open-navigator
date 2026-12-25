import { useLayoutEffect, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import NeutralLineNote from '../NeutralLineNote'
import PageBreadcrumb from '../PageBreadcrumb'
import PlaceControl from '../stance/PlaceControl'
import StoryShare from '../stance/StoryShare'
import { resolveSectionTown, siteHref, type ActiveSite, type SitePlace, type SiteSection } from '../../topicSites/topicSites'
import { scopeQuery } from '../../utils/dataStory'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import { storyHref } from '../../utils/storyPath'

interface Props {
  active: ActiveSite
  /** The place in the address: every link keeps it. */
  place: SitePlace
  /** The reader's town, when we know it: the town page's name in the menu, and the place it opens on. */
  town: { stateCode: string; city: string } | null
  /** The page's own heading, when it names a place; the section's title otherwise. */
  title?: string
  /** Exactly what the page's data covers: "National", "Alabama", "Tuscaloosa, Alabama". */
  scopeLabel: string
  /** Why the page shows a wider place than the one asked for. */
  note?: ReactNode
  /** The front page's heading, a finding from the record. The other pages have their own. */
  headline: ReactNode
  share: { title: string; text?: string }
  placeOpen: boolean
  onPlaceOpenChange: (open: boolean) => void
  onApply: (stateCode: string | null, city: string | null) => void
  children: ReactNode
}

const TAB = 'block whitespace-nowrap px-1 py-1.5 text-[13px] font-semibold sm:px-2.5 sm:py-3 sm:text-[15px]'
const ON = 'text-gray-900 shadow-[inset_0_-3px_0_#0f766e]'
const OFF = 'text-gray-600 hover:text-gray-900'

/** The menu's word for a page: the reader's own town or state, once we know it. */
export function sectionLabel(s: SiteSection, place: SitePlace, town: { city: string } | null): string {
  if (s.names === 'town' && town) return town.city
  if (s.names === 'state' && place.stateCode) return STATE_CODE_TO_NAME[place.stateCode] ?? s.label
  return s.label
}

/** The frame every page of a topic site shares (#5254): the way back, the place, the menu, the heading and the neutral line. */
export default function TopicSiteFrame({ active, place, town, title, scopeLabel, note, headline, share, placeOpen, onPlaceOpenChange, onApply, children }: Props) {
  const { site, section } = active
  // The sections differ only by `?section=`, and ScrollToTop leaves /stories/* to the story, so a site page does its own.
  useLayoutEffect(() => {
    window.scrollTo({ top: 0, left: 0, behavior: 'instant' as ScrollBehavior })
  }, [site.slug, section?.id])
  const query = new URLSearchParams({ screen: 'overview' })
  if (place.stateCode && place.city) query.set('city', place.city)
  return (
    <div className="mx-auto max-w-6xl px-4 pb-16 pt-4" data-testid="topic-site">
      <PageBreadcrumb
        testId="topic-site-crumbs"
        items={[
          { label: 'National', to: `/stories${scopeQuery({ stateCode: place.stateCode ?? undefined, city: place.city ?? null })}` },
          { label: site.name, to: section ? siteHref(site.slug, null, place) : null },
          ...(section ? [{ label: sectionLabel(section, place, town) }] : []),
        ]}
      />
      <nav aria-label={`${site.name} pages`} className="border-y-2 border-gray-900" data-testid="topic-site-menu">
        <ul className="flex flex-wrap items-center gap-x-3 gap-y-0.5 py-1 sm:gap-x-1 sm:py-0">
          <li>
            <Link to={siteHref(site.slug, null, place)} aria-current={section ? undefined : 'page'} className={`${TAB} ${section ? OFF : ON}`}>
              {site.name}
            </Link>
          </li>
          {site.sections.map((s) => {
            const here = section?.id === s.id
            const linkPlace = s.national ? {} : (resolveSectionTown(s, place, town) ?? place)
            return (
              <li key={s.id}>
                <Link to={siteHref(site.slug, s.id, linkPlace)} aria-current={here ? 'page' : undefined} className={`${TAB} ${here ? ON : OFF}`}>
                  {sectionLabel(s, place, town)}
                </Link>
              </li>
            )
          })}
        </ul>
      </nav>
      <header className="mt-6 flex items-start justify-between gap-x-4">
        <div className="min-w-0 max-w-3xl flex-1">
          <h1 className="text-2xl font-bold text-gray-900 sm:text-3xl">{section ? (title ?? section.title) : headline}</h1>
          {/* The label says exactly what the page covers, and changes it (web_app/CLAUDE.md). A div: the picker's dialog is one. */}
          <div className="folio topic-site-bit text-base text-gray-700" style={HOUSE_STYLE} data-testid="topic-site-scope">
            Showing{' '}
            <PlaceControl
              variant="blank"
              display={scopeLabel}
              stateCode={place.stateCode ?? undefined}
              city={place.city ?? null}
              open={placeOpen}
              onOpenChange={onPlaceOpenChange}
              onApply={onApply}
            />
          </div>
          {note && <div className="folio topic-site-bit" style={HOUSE_STYLE}>{note}</div>}
        </div>
        <div className="folio topic-site-bit" style={HOUSE_STYLE}>
          <StoryShare title={share.title} text={share.text} />
        </div>
      </header>
      {children}
      <footer className="mt-12 border-t border-gray-300 pt-4">
        <Link to={storyHref(site.slug, place.stateCode, query)} className="font-semibold text-teal-800 underline underline-offset-2">
          Read all of this as one story
        </Link>
        <NeutralLineNote />
      </footer>
    </div>
  )
}

/** The front page's tiles: one per page, with the finding that page opens on. */
export function TopicSiteTiles({ tiles }: { tiles: readonly { id: string; label: string; line: string | null; href: string }[] }) {
  return (
    <ul className="mt-8 grid gap-4 sm:grid-cols-2 lg:grid-cols-3" data-testid="topic-site-tiles">
      {tiles.map((t) => (
        <li key={t.id}>
          <Link to={t.href} className="block h-full rounded-xl border border-gray-200 bg-white p-5 hover:border-teal-700 focus-visible:outline focus-visible:outline-2 focus-visible:outline-teal-700">
            <h2 className="text-lg font-bold text-gray-900">{t.label}</h2>
            {t.line && <p className="mt-1 text-base text-gray-700">{t.line}</p>}
          </Link>
        </li>
      ))}
    </ul>
  )
}

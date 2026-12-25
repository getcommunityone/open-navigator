import type { ReactNode } from 'react'
import { useSavedLocation } from '../../contexts/LocationContext'
import { resolveSectionTown, siteHref, type ActiveSite, type SiteSection } from '../../topicSites/topicSites'
import { HOUSE_STYLE } from '../../utils/houseTheme'
import { placeToScope } from '../../utils/placeScope'
import { MIN_SCOPE_MEETINGS } from '../../utils/resolveStoryScope'
import { STATE_CODE_TO_NAME } from '../../utils/stateMapping'
import InlineSkeleton from '../loading/InlineSkeleton'
import { ActiveScreenContext, type ActiveScreenStore } from '../stance/ActiveScreen'
import NewsBlock from '../stance/NewsBlock'
import ScopeNote from '../stance/ScopeNote'
import { TopicSiteCrashes, TopicSiteStreets } from './TopicSiteCrashes'
import TopicSiteFrame, { TopicSiteTiles, sectionLabel } from './TopicSiteFrame'
import { TopicSiteCareBefore, TopicSiteCareNear, TopicSiteCarePaying } from './TopicSiteCare'
import TopicSiteDecisionSearch from './TopicSiteDecisionSearch'
import TopicSiteEvents from './TopicSiteEvents'
import TopicSiteHelp from './TopicSiteHelp'
import TopicSiteJobCenters from './TopicSiteJobCenters'
import TopicSiteLayoff from './TopicSiteLayoff'
import TopicSiteRules from './TopicSiteRules'
import TopicSiteState from './TopicSiteState'
import { PickTown, TopicSiteTown, TopicSiteWhoDecides } from './TopicSiteTown'

interface Props {
  active: ActiveSite
  /** The place in the address. Links and the town and state pages speak for it. */
  asked: { stateCode: string | null | undefined; city: string | null | undefined }
  /** The place the topic's own counts speak for, which steps up when a town has too few meetings, and its label. */
  counted: { stateCode: string | null | undefined; city: string | null | undefined; label: string }
  /** Why the counts stepped up, or null. */
  stepped: { reason: string | null; short?: string | null; level: string } | null
  /** A new place is on its way: no old finding is shown under it. */
  pending?: boolean
  /** The front page's finding, or null while it loads. */
  headline: ReactNode
  /** What follows the finding: the count, how we counted, Follow. */
  lead: ReactNode
  /** A story screen's own headline, for the front page's tile, or null while it loads. */
  lineOf: (screenId: string) => string | null
  share: { title: string; text?: string }
  placeOpen: boolean
  onPlaceOpenChange: (open: boolean) => void
  onApply: (stateCode: string | null, city: string | null) => void
  store: ActiveScreenStore
  /** The page's story screens, drawn by the story itself. */
  panels: ReactNode
}

// `topic-story` carries the styles of the topic stories' lists; the data centers story doesn't use them.
const PANELS = 'folio stance-game stance-story topic-story topic-site-panels'
/** The tile's line for a page none of whose screens has a record. */
export const NOTHING_YET = 'Nothing on record here yet.'

/** A tile speaks for the first of its page's screens that has something to say. */
export function tileLine(screens: readonly string[], lineOf: (id: string) => string | null): string | null {
  for (const id of screens) {
    const line = lineOf(id)
    if (line !== NOTHING_YET) return line
  }
  return NOTHING_YET
}

/** What the page's label covers when it isn't the story's own place: the town, or the state, in the address. */
function ownScope(s: SiteSection | null): 'town' | 'state' | null {
  if (s?.extra === 'town' || s?.extra === 'who-decides' || s?.extra === 'decision-search' || s?.town === 'asked') return 'town'
  return s?.extra === 'state' || s?.extra === 'rental-rules' || s?.extra === 'crashes' || s?.extra === 'care-paying' || s?.extra === 'layoff' ? 'state' : null
}

/** One page of a topic site (#5254): the front page, or a menu page with the story's screens and what the site adds to them. */
export default function TopicSitePage({ active, asked, counted, stepped, pending = false, headline, lead, lineOf, share, placeOpen, onPlaceOpenChange, onApply, store, panels }: Props) {
  const { site, section } = active
  const saved = placeToScope(useSavedLocation())
  const savedTown = saved?.city ? { stateCode: saved.stateCode, city: saved.city } : null
  const town = asked.stateCode && asked.city ? { stateCode: asked.stateCode, city: asked.city } : savedTown
  const effectiveTown = section?.national ? null : resolveSectionTown(section, asked, savedTown)
  const pagePlace = section?.national ? { stateCode: null, city: null } : (effectiveTown ?? asked)
  const own = section?.national ? null : ownScope(section)
  const stateName = pagePlace.stateCode ? (STATE_CODE_TO_NAME[pagePlace.stateCode] ?? pagePlace.stateCode) : 'National'
  const scopeLabel = section?.national ? 'National' : own ? (own === 'town' && pagePlace.city ? `${pagePlace.city}, ${stateName}` : stateName) : counted.label
  const ownName = section?.extra === 'town' ? pagePlace.city : section?.extra === 'state' && pagePlace.stateCode ? stateName : null
  const pick = () => onPlaceOpenChange(true)
  const needsTown = Boolean(section?.town && !pagePlace.city)
  const tooFew = section?.town === 'counted' && Boolean(pagePlace.city) && !counted.city

  // One news list per site (#5357): on its Latest page, or on the front page of a site without one.
  const showNews = section ? section.extra === 'news' : !site.sections.some((s) => s.extra === 'news')

  return (
    <TopicSiteFrame
      active={active}
      place={section?.national ? {} : asked}
      town={town}
      title={ownName ? `${site.name} in ${ownName}` : undefined}
      scopeLabel={scopeLabel}
      note={!own && !section?.national && !tooFew && stepped?.reason ? <ScopeNote short={stepped.short ?? stepped.reason} full={stepped.reason} level={stepped.level} /> : undefined}
      headline={
        headline ?? (
          <>
            <span className="sr-only">Loading {site.subject}</span>
            <InlineSkeleton width="18rem" />
          </>
        )
      }
      share={share}
      placeOpen={placeOpen}
      onPlaceOpenChange={onPlaceOpenChange}
      onApply={onApply}
    >
      {!section && (
        <>
          {!pending && <div className={PANELS} data-mode="stacked" style={HOUSE_STYLE}>{lead}</div>}
          <TopicSiteTiles
            tiles={site.sections.map((s) => {
              const linkPlace = s.national ? {} : (resolveSectionTown(s, asked, savedTown) ?? asked)
              return {
                id: s.id,
                label: sectionLabel(s, asked, town),
                line: pending ? null : s.extra === 'town' ? (town ? `What ${town.city}’s own meetings said, and what is coming up there.` : 'See what your own town’s meetings said.') : (s.line ?? tileLine(s.screens, lineOf)),
                href: siteHref(site.slug, s.id, linkPlace),
              }
            })}
          />
        </>
      )}
      {section?.extra === 'town' && <TopicSiteTown site={site} stateCode={pagePlace.stateCode} city={pagePlace.city} onAskPlace={pick} />}
      {section?.extra === 'who-decides' && <TopicSiteWhoDecides site={site} stateCode={pagePlace.stateCode} city={pagePlace.city} onAskPlace={pick} />}
      {section?.extra === 'state' && <TopicSiteState site={site} stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'rental-rules' && <TopicSiteRules site={site} sectionId={section.id} stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'crashes' && <TopicSiteCrashes site={site} sectionId={section.id} stateCode={pagePlace.stateCode} />}
      {section?.extra === 'crash-streets' && pagePlace.stateCode && pagePlace.city && <TopicSiteStreets stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'help' && <TopicSiteHelp tag={section.help!} stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'events' && pagePlace.stateCode && pagePlace.city && <TopicSiteEvents stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'decision-search' && <TopicSiteDecisionSearch search={section.search!} stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'care-near' && <TopicSiteCareNear />}
      {section?.extra === 'care-paying' && <TopicSiteCarePaying site={site} sectionId={section.id} stateCode={pagePlace.stateCode} />}
      {section?.extra === 'care-before' && <TopicSiteCareBefore stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'job-centers' && pagePlace.stateCode && pagePlace.city && <TopicSiteJobCenters stateCode={pagePlace.stateCode} city={pagePlace.city} />}
      {section?.extra === 'layoff' && <TopicSiteLayoff site={site} sectionId={section.id} stateCode={pagePlace.stateCode} />}
      {needsTown ? (
        <PickTown why="Choose a town for this page." onAskPlace={pick} />
      ) : tooFew ? (
        <PickTown why={`This page needs at least ${MIN_SCOPE_MEETINGS} meetings in ${asked.city} where ${site.subject} came up. Try another town.`} onAskPlace={pick} />
      ) : (
        (showNews || !!section?.screens.length) && (
          <div className={`topic-site-after ${PANELS}`} data-mode="stacked" style={HOUSE_STYLE}>
            {showNews && <NewsBlock topic={site.slug} stateCode={counted.stateCode} city={counted.city} scopeLabel={counted.label} />}
            <ActiveScreenContext.Provider value={store}>{panels}</ActiveScreenContext.Provider>
          </div>
        )
      )}
    </TopicSiteFrame>
  )
}

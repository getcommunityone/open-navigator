import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import type { PlacePhoto } from '../../api/placePhoto'
import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import { headerPlace } from '../../utils/headerPlace'
import { searchScopeLabel, townSearchPlace, type SearchPlace } from '../../utils/searchSection'
import HeaderSearch from '../HeaderSearch'
import { PlacePhotoCredit } from '../PlacePhotoHeader'
import { PictureCredit } from '../StoryPicture'
import { TownAnswerView, townProblem, useTownFinder, type TownPhase } from './FindMyTown'

export interface HomeTown {
  stateCode: string
  /** A city, or a county for a reader outside any city. */
  name: string
  /** Its record, when the reader's saved place has one: the name alone can fit two towns. */
  id?: string
}

function withId(town: HomeTown, saved: Partial<LocationData> | null): HomeTown {
  const id = savedPlaceId(saved, town.stateCode, town.name)
  return id ? { ...town, id } : town
}

/**
 * The reader's town on home (#4138): the address's place, else the saved one; null for National, for a whole state and for a
 * first visit. A state the map is drilled into is not the reader's town, so it never changes this block.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function homeTown(
  params: URLSearchParams,
  saved: Partial<LocationData> | null,
): HomeTown | null {
  if (params.get('scope') === 'national') return null
  const urlState = (params.get('state') ?? '').trim().toUpperCase()
  if (urlState.length === 2) {
    const city = (params.get('city') ?? '').trim()
    return city ? withId({ stateCode: urlState, name: city }, saved) : null
  }
  const stateCode = (saved?.state ?? '').trim().toUpperCase()
  const name = (saved?.city ?? '').trim() || (saved?.county ?? '').trim()
  return stateCode.length === 2 && name ? withId({ stateCode, name }, saved) : null
}

/** The words in the one box on Home: it takes a town or a ZIP as well as words to search for. */
// eslint-disable-next-line react-refresh/only-export-components
export const HERO_SEARCH_WORDS = 'Town, ZIP, topic or decision'
/** The button before a town is known. It opens the town picker: no email address is asked for until a town is. */
// eslint-disable-next-line react-refresh/only-export-components
export const WEEKLY_NO_TOWN = 'Get weekly email'

/**
 * The record the weekly email is for: the saved place's own id, else the one place the address's state and name fit, when
 * it is a city or a town (the rule `NewsletterSignupByName` uses for a town known by name). Undefined while it isn't known.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function weeklyPlaceId(
  town: HomeTown,
  record: { jurisdiction_id: string; jurisdiction_type?: string | null } | null | undefined,
): string | undefined {
  if (town.id) return town.id
  return record && ['city', 'town'].includes(record.jurisdiction_type ?? '') ? record.jurisdiction_id : undefined
}

/**
 * What the box searches: the reader's town; else the state the address or the saved place names (the header's own rule,
 * so a search from `/?state=AL` stays in Alabama); else the whole country. National in the address is the whole country.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function heroSearchPlace(
  params: URLSearchParams,
  saved: Partial<LocationData> | null,
  town: HomeTown | null,
  record: Parameters<typeof townSearchPlace>[1],
): Partial<SearchPlace> {
  if (town) return townSearchPlace(town, record)
  if (params.get('scope') === 'national') return {}
  const place = headerPlace(params, saved)
  if (!place) return {}
  const city = place.city ?? ''
  return { stateCode: place.stateCode, city, label: searchScopeLabel(place.stateCode, city) }
}

const INK = '#1c1917'
const TEAL_DARK = '#0f766e'

// The band is above the feed but under the header (z-index 50), and it doesn't clip: the search box's drop-down opens
// over the feed below. Only the picture's own layer is clipped.
const HERO_CSS = `
.home-hero-wrap { box-sizing: border-box; max-width: 1240px; margin: 0 auto; padding: 10px 12px 0; }
.home-hero { position: relative; z-index: 10; border-radius: 16px; background: #0c1f1c; color: #fff; }
.home-hero .hh-pic { position: absolute; inset: 0; overflow: hidden; border-radius: inherit; }
.home-hero .hh-pic img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: center 35%; }
.home-hero .hh-pic::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(12,31,28,0.94) 0%, rgba(12,31,28,0.8) 50%, rgba(12,31,28,0.35) 100%); }
.home-hero .hh-in { position: relative; box-sizing: border-box; padding: 18px 16px 30px; }
.home-hero .hh-title { margin: 0; max-width: 20em; font-size: 28px; font-weight: 800; line-height: 1.1; letter-spacing: -0.01em; color: #fff; text-wrap: balance; }
.home-hero .hh-sub { margin: 8px 0 0; max-width: 52em; font-size: 15px; line-height: 1.4; color: #f5f5f4; }
.home-hero .hh-search { position: relative; display: flex; align-items: stretch; box-sizing: border-box; height: 52px; max-width: 700px; margin-top: 16px; border: 2px solid #fff; border-radius: 12px; background: #fff; }
.home-hero .hh-search:focus-within { box-shadow: 0 0 0 3px rgba(94,234,212,0.85); }
/* The type list stays on a phone, kept narrow while it says All, so the box's words still fit beside it. */
.home-hero .hh-search select { flex: none; width: 58px; padding: 0 0 0 8px; border: 0; border-right: 1px solid #d6d3d1; border-radius: 10px 0 0 10px; background: #f0efea; color: ${INK}; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; }
.home-hero .hh-search:not([data-kind="all"]) select { width: auto; max-width: 118px; }
.home-hero .hh-search input { flex: 1; width: 0; min-width: 0; padding: 0 8px; border: 0; outline: 0; background: transparent; color: ${INK}; font: inherit; font-size: 16px; text-overflow: ellipsis; }
.home-hero .hh-search input::placeholder { color: #57534e; opacity: 1; }
.home-hero .hh-search > button { flex: none; padding: 0 10px; border: 0; border-radius: 0 10px 10px 0; background: ${TEAL_DARK}; color: #fff; font: inherit; font-size: 15px; font-weight: 700; cursor: pointer; }
.home-hero .hh-search > button:hover { background: #115e59; }
.home-hero .hh-search > [role="listbox"] { top: 100%; }
.home-hero .hh-panel { box-sizing: border-box; max-width: 700px; margin-top: 12px; padding: 12px 14px; border-radius: 12px; background: #fff; color: ${INK}; }
.home-hero .hh-panel > div:first-child { margin-top: 0; }
/* Over the feed the band is the question and the box alone, so the first decision is on the first screen (#5566). */
.home-hero[data-compact] .hh-in { padding-top: 14px; padding-bottom: 26px; }
.home-hero[data-compact] .hh-title { max-width: none; font-size: 24px; }
.home-hero[data-compact] .hh-search { margin-top: 12px; }
.home-hero .hh-panel [data-testid="zip-split-questions"] button { min-height: 44px; }
.home-hero .hh-weekly { max-width: 700px; margin-top: 12px; scroll-margin-top: var(--site-header-h, 104px); }
.home-hero .hh-weekly-row { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; }
.home-hero .hh-weekly-btn { min-height: 46px; padding: 0 22px; border: 0; border-radius: 12px; background: #99f6e4; color: #134e4a; font: inherit; font-size: 16px; font-weight: 700; cursor: pointer; }
.home-hero .hh-weekly-btn:hover { background: #5eead4; }
.home-hero .hh-sample { display: inline-flex; align-items: center; min-height: 44px; color: #fff; font-size: 16px; font-weight: 600; text-decoration: underline; text-underline-offset: 4px; }
.home-hero .hh-weekly-btn:focus-visible, .home-hero .hh-search > button:focus-visible { outline: 3px solid #5eead4; outline-offset: 2px; }
.home-hero .hh-note { margin: 6px 0 0; font-size: 14px; line-height: 1.35; color: #f5f5f4; }
.home-hero .hh-byname { display: inline-flex; align-items: center; min-height: 44px; margin-top: 4px; padding: 0; border: 0; background: none; color: #115e59; font: inherit; font-size: 16px; font-weight: 600; text-decoration: underline; text-underline-offset: 4px; cursor: pointer; }
.home-hero .hh-credit { position: absolute; right: 12px; bottom: 6px; margin: 0; font-size: 11px; line-height: 1.2; color: #e7e5e4; }
.home-hero .hh-credit p { margin: 0; max-width: none; font-size: inherit; color: inherit; }
.home-hero .hh-credit a { color: inherit; text-decoration: underline; text-underline-offset: 2px; }
@media (min-width: 640px) {
  .home-hero .hh-title { font-size: 40px; }
  .home-hero .hh-sub { font-size: 17px; }
  .home-hero .hh-search { height: 56px; }
  .home-hero .hh-search select, .home-hero .hh-search:not([data-kind="all"]) select { width: auto; max-width: none; padding: 0 4px 0 14px; }
  .home-hero .hh-search input { padding: 0 12px; }
  .home-hero .hh-search > button { padding: 0 18px; }
}
@media (min-width: 900px) {
  .home-hero-wrap { padding: 16px 24px 0; }
  .home-hero .hh-in { padding: 38px 40px 44px; }
  .home-hero .hh-title { font-size: 46px; max-width: 12em; }
  .home-hero .hh-sub { max-width: 32em; }
  .home-hero[data-compact] .hh-in { padding: 20px 40px 30px; }
  .home-hero[data-compact] .hh-title { font-size: 32px; }
}
`

/**
 * What went wrong with a ZIP typed in the band's box; null when nothing did. It names the ZIP, and leaves what to do next
 * to the button under it: a name typed in this box is searched for, not looked up as a town.
 */
// eslint-disable-next-line react-refresh/only-export-components
export function heroZipProblem(phase: TownPhase, zip: string): string | null {
  if (phase.step === 'answer' && phase.answer.kind === 'none') return `We couldn’t find ZIP code ${zip}.`
  return townProblem(phase, true)
}

/** The weekly email before a town is known: the button asks for the town first, and a real edition shows what comes. */
function HeroWeekly({ sample, onWeekly }: { sample: string | null; onWeekly?: () => void }) {
  return (
    <div id="town" className="hh-weekly" data-testid="home-weekly">
      <div className="hh-weekly-row">
        <button
          type="button"
          className="hh-weekly-btn"
          data-testid="home-weekly-pick-town"
          onClick={() => {
            onWeekly?.()
            window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))
          }}
        >
          {WEEKLY_NO_TOWN}
        </button>
        {sample && <Link to={sample} className="hh-sample" data-testid="home-weekly-sample">See a sample</Link>}
      </div>
      <p className="hh-note">Choose your town first. One email a week, on Mondays.</p>
    </div>
  )
}

/**
 * The top of home (`/`) (#5484, #5532, #5566, from the prototypes of 2026-12-28): a picture card with the question and the one
 * search box. Before a town is known it also has a line on who we are and the weekly email; over a feed it is a low band, as
 * the weekly email has its own box there. The picture is the reader's own town when we hold a photo of it. The box is the
 * header's own, drawn here instead of there, and it takes a ZIP as well: a ZIP is looked up the way "Find your town" does.
 */
export default function HomeHero({
  overFeed = false,
  place = {},
  photo,
  sample = null,
  onWeekly,
}: {
  /** The feed is under it (a town, a state or National is chosen), so the band is low. */
  overFeed?: boolean
  /** What the box searches: the reader's town, a state, or the whole country (`heroSearchPlace`). */
  place?: Partial<SearchPlace>
  /** The town's own photo; null when there is none or no town, undefined while it is looked up. No default: one would hide it. */
  photo: PlacePhoto | null | undefined
  /** The address of a real weekly edition; null until the API has named one. */
  sample?: string | null
  /** The weekly email's button was pressed: once a town is picked, the page goes to that town's box. */
  onWeekly?: () => void
}) {
  const id = useId()
  const finder = useTownFinder()
  const [zip, setZip] = useState('')
  const { phase } = finder
  const problem = heroZipProblem(phase, zip)
  // The address that failed, not a flag, so another town's photo is still tried.
  const [failed, setFailed] = useState<string | null>(null)
  const own = photo && photo.image_url !== failed ? photo : null
  const answered = phase.step === 'answer' && phase.answer.kind !== 'none'

  return (
    <div className="home-hero-wrap">
    <section className="home-hero" aria-labelledby="home-search-hero-h" data-testid="home-hero" data-compact={overFeed || undefined}>
      <style>{HERO_CSS}</style>
      <div className="hh-pic" aria-hidden="true">
        {own ? (
          <img src={own.image_url} alt="" decoding="async" data-testid="home-hero-photo" onError={() => setFailed(own.image_url)} />
        ) : photo === undefined ? null : (
          // The small file only where it is sharp enough: the browser chooses by the screen's width and density.
          <img
            src="/story-photos/city-hall.webp"
            srcSet="/story-photos/city-hall-400.webp 400w, /story-photos/city-hall.webp 1344w"
            sizes="100vw"
            alt=""
            width={1344}
            height={756}
            decoding="async"
            data-story-picture="city-hall"
          />
        )}
      </div>
      <div className="hh-in">
        <h1 id="home-search-hero-h" className="hh-title font-display">
          What is your local government deciding?
        </h1>
        {!overFeed && (
          <p className="hh-sub">
            {/* One line on a phone, so the topics are on the first screen. */}
            <span className="min-[640px]:hidden">Free access to meetings, votes and quotes.</span>
            <span className="max-[639px]:hidden">Search recorded meetings, votes, and quotes from local councils — free, from CommunityOne, a nonprofit.</span>
          </p>
        )}

        <HeaderSearch
          variant="hero"
          place={place}
          placeholder={HERO_SEARCH_WORDS}
          onZip={(typed) => {
            // One lookup at a time: a second ZIP pressed while the first is looked up is not shown beside its answer.
            if (phase.step === 'looking') return
            setZip(typed)
            void finder.look(typed)
          }}
          onEdit={finder.reset}
        />
        {(phase.step === 'looking' || problem || answered) && (
          <div className="hh-panel" data-testid="home-hero-zip">
            {phase.step === 'looking' && <p role="status">Finding the town for ZIP code {zip}…</p>}
            {problem && (
              <p role="alert" className="font-semibold text-red-700">
                {problem}
              </p>
            )}
            <TownAnswerView id={id} finder={finder} />
            {/* This box searches a typed name; the town picker looks a city or county up, so the way there is here. */}
            {phase.step !== 'looking' && (
              <button type="button" className="hh-byname" data-testid="home-hero-by-name" onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}>
                Find your town by city or county
              </button>
            )}
          </div>
        )}

        {!overFeed && <HeroWeekly sample={sample} onWeekly={onWeekly} />}
      </div>
      {own ? (
        <div className="hh-credit"><PlacePhotoCredit photo={own} /></div>
      ) : photo !== undefined && (
        <p className="hh-credit">
          <PictureCredit />
        </p>
      )}
    </section>
    </div>
  )
}

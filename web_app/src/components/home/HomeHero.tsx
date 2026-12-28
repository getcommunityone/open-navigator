import { useId, useState } from 'react'
import { Link } from 'react-router-dom'
import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import { OPEN_FIND_TOWN_EVENT } from '../../utils/nextSteps'
import type { SearchPlace } from '../../utils/searchSection'
import HeaderSearch from '../HeaderSearch'
import NewsletterSignup from '../NewsletterSignup'
import { PictureCredit } from '../StoryPicture'
import { TownAnswerView, townProblem, useTownFinder } from './FindMyTown'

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
export const WEEKLY_NO_TOWN = 'Get your town’s weekly email'

/** "Tuscaloosa’s", "Athens’". */
// eslint-disable-next-line react-refresh/only-export-components
export function possessive(name: string): string {
  return /s$/i.test(name) ? `${name}’` : `${name}’s`
}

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

const INK = '#1c1917'
const TEAL_DARK = '#0f766e'

// The band is above the feed but under the header (z-index 50), and it doesn't clip: the search box's drop-down opens
// over the feed below. Only the picture's own layer is clipped.
const HERO_CSS = `
.home-hero { position: relative; z-index: 10; background: #0c1f1c; color: #fff; }
.home-hero .hh-pic { position: absolute; inset: 0; overflow: hidden; }
.home-hero .hh-pic img { display: block; width: 100%; height: 100%; object-fit: cover; object-position: center 35%; }
.home-hero .hh-pic::after { content: ''; position: absolute; inset: 0; background: linear-gradient(90deg, rgba(12,31,28,0.94) 0%, rgba(12,31,28,0.84) 55%, rgba(12,31,28,0.6) 100%); }
.home-hero .hh-in { position: relative; box-sizing: border-box; max-width: 1240px; margin: 0 auto; padding: 20px 16px 30px; }
.home-hero .hh-title { margin: 0; max-width: 20em; font-size: 28px; font-weight: 800; line-height: 1.1; letter-spacing: -0.01em; color: #fff; text-wrap: balance; }
.home-hero .hh-sub { margin: 8px 0 0; max-width: 52em; font-size: 15px; line-height: 1.4; color: #f5f5f4; }
.home-hero .hh-search { position: relative; display: flex; align-items: stretch; box-sizing: border-box; height: 52px; max-width: 700px; margin-top: 16px; border: 2px solid #fff; border-radius: 12px; background: #fff; }
.home-hero .hh-search:focus-within { box-shadow: 0 0 0 3px rgba(94,234,212,0.85); }
/* A phone has no room for the type list beside the words: the same types are the first row of the drop-down. */
.home-hero .hh-search select { display: none; flex: none; padding: 0 4px 0 14px; border: 0; border-right: 1px solid #d6d3d1; border-radius: 10px 0 0 10px; background: #f0efea; color: ${INK}; font: inherit; font-size: 14px; font-weight: 700; cursor: pointer; }
.home-hero .hh-search input { flex: 1; width: 0; min-width: 0; padding: 0 12px; border: 0; border-radius: 10px; outline: 0; background: transparent; color: ${INK}; font: inherit; font-size: 16px; text-overflow: ellipsis; }
.home-hero .hh-search input::placeholder { color: #57534e; opacity: 1; }
.home-hero .hh-search > button { flex: none; padding: 0 18px; border: 0; border-radius: 0 10px 10px 0; background: ${TEAL_DARK}; color: #fff; font: inherit; font-size: 15px; font-weight: 700; cursor: pointer; }
.home-hero .hh-search > button:hover { background: #115e59; }
.home-hero .hh-search > [role="listbox"] { top: 100%; }
.home-hero .hh-panel { box-sizing: border-box; max-width: 700px; margin-top: 12px; padding: 12px 14px; border-radius: 12px; background: #fff; color: ${INK}; }
.home-hero .hh-panel > div:first-child { margin-top: 0; }
.home-hero .hh-weekly { display: flex; flex-wrap: wrap; align-items: center; gap: 4px 18px; max-width: 700px; margin-top: 14px; scroll-margin-top: var(--site-header-h, 104px); }
.home-hero .hh-weekly-btn { min-height: 46px; padding: 0 18px; border: 1.5px solid #5eead4; border-radius: 10px; background: ${TEAL_DARK}; color: #fff; font: inherit; font-size: 15px; font-weight: 700; cursor: pointer; }
.home-hero .hh-weekly-btn:hover { background: #115e59; }
.home-hero .hh-weekly-btn:focus-visible, .home-hero .hh-search > button:focus-visible { outline: 3px solid #5eead4; outline-offset: 2px; }
.home-hero .hh-note { margin: 0; font-size: 14px; line-height: 1.35; color: #f5f5f4; }
.home-hero .hh-weekly.hh-panel { display: flex; margin-top: 14px; }
.home-hero .hh-edition { display: inline-flex; align-items: center; min-height: 44px; font-size: 15px; font-weight: 600; color: #115e59; text-decoration: underline; text-underline-offset: 4px; }
.home-hero .hh-credit { position: absolute; right: 12px; bottom: 5px; margin: 0; font-size: 11px; line-height: 1.2; color: #e7e5e4; }
.home-hero .hh-credit a { color: inherit; text-decoration: underline; text-underline-offset: 2px; }
@media (min-width: 640px) {
  .home-hero .hh-title { font-size: 40px; }
  .home-hero .hh-sub { font-size: 17px; }
  .home-hero .hh-search { height: 56px; }
  .home-hero .hh-search select { display: block; }
}
@media (min-width: 900px) {
  .home-hero .hh-in { padding: 34px 24px 40px; }
}
`

/** The weekly email, for the reader's town when we know it, and the way to choose a town when we don't. */
function HeroWeekly({ town, placeId }: { town: HomeTown | null; placeId: string | undefined }) {
  if (!town) {
    return (
      <div id="town" className="hh-weekly" data-testid="home-weekly">
        <button
          type="button"
          className="hh-weekly-btn"
          data-testid="home-weekly-pick-town"
          onClick={() => window.dispatchEvent(new CustomEvent(OPEN_FIND_TOWN_EVENT))}
        >
          {WEEKLY_NO_TOWN}
        </button>
        <p className="hh-note">Choose your town first. One email a week, on Mondays.</p>
      </div>
    )
  }
  // A town we hold no record of has no weekly email to offer; its page and its meetings are in the place card below.
  if (!placeId) return <div id="town" data-testid="home-weekly" />
  return (
    // On white: the sign-up opens into a form, a question or a sentence, and each has to be readable.
    <div id="town" className="hh-weekly hh-panel" data-testid="home-weekly">
      <NewsletterSignup
        key={placeId}
        jurisdictionId={placeId}
        placeName={town.name}
        buttonLabel={`Get ${possessive(town.name)} weekly email`}
        showEditionLink={false}
        brief
      />
      <Link to={`/this-week/${encodeURIComponent(placeId)}`} className="hh-edition" data-testid="home-weekly-edition">
        See this week’s edition
      </Link>
    </div>
  )
}

/**
 * The top of home (`/`), the same for every reader (#5484, from the three prototypes of 2026-12-28): the question, the one
 * search box, and the town's weekly email. The box is the header's own, drawn here instead of there, and it takes a ZIP
 * as well: a ZIP is looked up the way "Find your town" does.
 */
export default function HomeHero({
  town,
  record,
  place = {},
}: {
  town: HomeTown | null
  /** The town's record once it has loaded, for a town the address names without an id. */
  record?: { jurisdiction_id: string; jurisdiction_type?: string | null } | null
  /** What the box searches: the reader's town, or the whole country. */
  place?: Partial<SearchPlace>
}) {
  const id = useId()
  const finder = useTownFinder()
  const [zip, setZip] = useState('')
  const { phase } = finder
  const problem = townProblem(phase, true)
  const answered = phase.step === 'answer' && phase.answer.kind !== 'none'

  return (
    <section className="home-hero" aria-labelledby="home-search-hero-h" data-testid="home-hero">
      <style>{HERO_CSS}</style>
      <div className="hh-pic" aria-hidden="true">
        <picture>
          <source media="(max-width: 640px)" srcSet="/story-photos/city-hall-400.webp" />
          <img src="/story-photos/city-hall.webp" alt="" width={1344} height={756} decoding="async" data-story-picture="city-hall" />
        </picture>
      </div>
      <div className="hh-in">
        <h1 id="home-search-hero-h" className="hh-title font-display">
          What is your local government deciding?
        </h1>
        <p className="hh-sub">
          Search recorded meetings, votes, and quotes from local councils — free, from CommunityOne, a nonprofit.
        </p>

        <HeaderSearch
          variant="hero"
          place={place}
          placeholder={HERO_SEARCH_WORDS}
          onZip={(typed) => {
            setZip(typed)
            void finder.look(typed)
          }}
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
          </div>
        )}

        <HeroWeekly town={town} placeId={town ? weeklyPlaceId(town, record) : undefined} />
      </div>
      <p className="hh-credit">
        <PictureCredit />
      </p>
    </section>
  )
}

import { Link } from 'react-router-dom'
import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
import { FOLLOW_UPDATES_LABEL } from '../../utils/newsletter'
import { townPath } from '../../utils/townPaths'
import FindMyTown from './FindMyTown'
import HomeYourTown from './HomeYourTown'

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

const DOORS = [
  { key: 'town', title: 'Your Town', line: 'Local news, meetings, decisions and community information.', path: '/your-town' },
  { key: 'stories', title: 'Data Stories', line: 'Understand the issues shaping communities.', path: '/stories' },
  { key: 'search', title: 'Search Public Records', line: 'Find meetings, officials, organizations and decisions.', path: '/search' },
] as const

/**
 * The top of home (#4138): what the site is for, one box to find your town, and the three main sections. A phone has those
 * sections in its bottom bar (PhoneNav), so they aren't repeated here, and the map below stays close (#5101).
 */
export default function HomeHero({ town, query }: { town: HomeTown | null; query: string }) {
  // A county reader's town is the county, which the page's own query leaves out.
  const townQuery = town ? `?${new URLSearchParams({ state: town.stateCode, city: town.name })}` : query
  return (
    <section className="border-b border-gray-200 bg-white" aria-labelledby="home-hero-h" data-testid="home-hero">
      <div className="mx-auto max-w-6xl px-4 pb-4 pt-4 sm:px-6 sm:pb-2 sm:pt-6">
        {town ? (
          <HomeYourTown key={`${town.stateCode}|${town.name}`} town={town} />
        ) : (
          <div className="grid gap-x-12 gap-y-4 lg:grid-cols-2">
            <div>
              <h1 id="home-hero-h" className="font-display text-balance text-3xl font-bold leading-tight text-gray-900 sm:text-4xl">
                Know what’s happening where you live.
              </h1>
              <p className="mt-2 text-pretty text-lg leading-snug text-gray-800">
                Discover local decisions, upcoming meetings, community issues and ways to make your voice heard. Free, from
                CommunityOne, a nonprofit.
              </p>
              <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-1">
                <button
                  type="button"
                  data-testid="first-screen-follow"
                  onClick={() => {
                    const input = document.querySelector<HTMLInputElement>('[data-testid="home-hero"] input')
                    input?.scrollIntoView({ behavior: 'smooth', block: 'center' })
                    input?.focus()
                  }}
                  className="inline-flex min-h-[44px] items-center rounded-xl bg-[#0f766e] px-5 text-base font-semibold text-white hover:bg-[#115e59]"
                >
                  {FOLLOW_UPDATES_LABEL}
                </button>
                <span className="text-xs text-gray-600">Pick your ZIP or city to subscribe to your town’s weekly email.</span>
              </div>
            </div>
            <FindMyTown />
          </div>
        )}
        <ul className="mt-3 hidden gap-x-8 border-t border-gray-300 sm:grid sm:grid-cols-3" aria-label="Main sections" data-testid="home-doors">
          {DOORS.map((d) => (
            <li key={d.key}>
              <Link to={d.key === 'town' && town?.id ? townPath(town.id) : `${d.path}${d.key === 'town' ? townQuery : query}`} className="group block py-3 text-gray-900 no-underline">
                <span className="text-xl font-bold text-teal-800 group-hover:underline">
                  {d.title} <span aria-hidden="true">→</span>
                </span>
                <span className="mt-1 block text-base text-gray-700">{d.line}</span>
              </Link>
            </li>
          ))}
        </ul>
      </div>
    </section>
  )
}

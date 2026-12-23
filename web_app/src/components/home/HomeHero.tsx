import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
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

/**
 * Compact top bar for home (#4138, #5116): what the site is for and one box to find your town.
 * The duplicate 3-column section links are removed because Your Town, Data Stories and Search already sit in the header
 * (and PhoneNav on phones), keeping the interactive map above the fold on desktop.
 */
export default function HomeHero({ town }: { town: HomeTown | null; query?: string }) {
  return (
    <section className="border-b border-gray-200 bg-white" aria-labelledby="home-hero-h" data-testid="home-hero">
      <div className="mx-auto max-w-6xl px-4 py-3 sm:px-6 sm:py-4">
        {town ? (
          <HomeYourTown key={`${town.stateCode}|${town.name}`} town={town} />
        ) : (
          <div className="grid items-center gap-x-10 gap-y-3 lg:grid-cols-[1fr_auto]">
            <div>
              <h1 id="home-hero-h" className="font-display text-balance text-2xl font-bold leading-tight text-gray-900 sm:text-3xl">
                Know what’s happening where you live.
              </h1>
              <p className="mt-1 text-pretty text-sm leading-snug text-gray-700 sm:text-base">
                Discover local decisions, upcoming meetings, community issues and ways to make your voice heard. Free, from
                CommunityOne, a nonprofit.
              </p>
            </div>
            <FindMyTown />
          </div>
        )}
      </div>
    </section>
  )
}

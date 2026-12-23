import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'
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
 * Top town banner for home (#4138, #5116): shown ONLY when the reader has a town selected.
 * On first visit / National view (town === null), home opens directly into the live National map
 * without forcing a ZIP-code entry wall.
 */
export default function HomeHero({ town }: { town: HomeTown | null; query?: string }) {
  if (!town) return null
  return (
    <section className="border-b border-gray-200 bg-white" aria-label="Your town" data-testid="home-hero">
      <div className="mx-auto max-w-6xl px-4 py-3 sm:px-6 sm:py-4">
        <HomeYourTown key={`${town.stateCode}|${town.name}`} town={town} />
      </div>
    </section>
  )
}

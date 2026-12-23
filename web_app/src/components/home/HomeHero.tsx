import type { LocationData } from '../../contexts/LocationContext'
import { savedPlaceId } from '../../contexts/savedPlace'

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
 * Home (`/`) always opens directly on the live tile map (#5116) — neither forcing a ZIP-code entry wall
 * nor hijacking the first screen with the saved town's weekly block (which lives on Your Town).
 */
export default function HomeHero(_props: { town: HomeTown | null; query?: string }) {
  return null
}

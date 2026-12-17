import { HOUSE_THEME } from '../../utils/houseTheme'
import { SITE_INK } from './siteMarkers'
import type { LocationKind } from '../../api/entertainmentLocations'

/**
 * The Venues and parks layer's two marks (#3978): music venues, arenas and stadiums are round and in the locations ink
 * (#3101); parks are square and amber. Never green or red, which mean "for" and "against" on our maps.
 */
export const VENUE_COLOR = SITE_INK
export const PARK_COLOR = HOUSE_THEME.seg[1]!

export type VenueGroup = 'venue' | 'park'

/** Music venues and arenas or stadiums are one mark (the owner's "music venues"); parks the other. */
export const venueGroup = (k: LocationKind): VenueGroup => (k === 'park' ? 'park' : 'venue')
/** The number on an amber park square: white on amber is too faint to read. */
export const PARK_INK = '#1c1917'

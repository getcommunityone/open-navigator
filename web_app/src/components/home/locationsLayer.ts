import { MEETINGS_NONE } from './shapeMeasure'

/**
 * #2792: with the data center locations layer on, a drilled state's counties are one plain colour (the map colour rule's
 * "nothing to show" grey, the same constant as the meetings ramp's plain row), never the comment colours: one layer at a time.
 */
export const LOCATIONS_COUNTY_FILL = MEETINGS_NONE

/** A county's fill: the plain colour when locations are on, else whatever the comment layers say. */
export function countyFillWithLocations(locationsOn: boolean, otherwise: () => string): string {
  return locationsOn ? LOCATIONS_COUNTY_FILL : otherwise()
}

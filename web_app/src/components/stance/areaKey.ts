import type { LegendItem } from '../chart/ChartFrame'
import { HOUSE_THEME } from '../../utils/houseTheme'
import { LOCATIONS_COUNTY_FILL } from '../home/locationsLayer'

/** The key entry for the shaded shapes under a clustered locations map (#3765, #4023): the fills `AreaBasemap` draws. */
export function areaKey(stateCode: string | null): LegendItem {
  return stateCode ? { key: 'area-county', label: 'County', color: LOCATIONS_COUNTY_FILL, shape: 'square' } : { key: 'area-state', label: 'State', color: HOUSE_THEME.neutral, shape: 'square' }
}

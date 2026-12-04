import { createContext, useContext } from 'react'

/**
 * Where a story screen's maps draw their hover card (#1768): the empty place `StoryScreenFrame` keeps in its text column, at the
 * lower left beside the map. Null where there is none (a phone, or a page that is not a story screen).
 */
const MapCardSlotContext = createContext<HTMLElement | null>(null)

export const MapCardSlotProvider = MapCardSlotContext.Provider

/** The place for the card: the page's own `cardSlot` when it gives one (the home page), else the screen's, else null. */
export function useMapCardSlot(prop?: HTMLElement | null): HTMLElement | null {
  const fromScreen = useContext(MapCardSlotContext)
  return prop ?? fromScreen
}

// The home page's story -> outcomes strip (#1302): its cards and where each one opens.

/** The list a card counts (#2594); `outcomeCardHref` turns it into the story screen that lists it. */
export type OutcomeList = 'upcoming' | 'meetings' | 'votes' | 'bills' | 'ballot' | 'news' | 'locations'

export interface OutcomeCard {
  key: string
  eyebrow: string
  /** The one real number, or null while loading / unavailable (shown as a dash, never a stand-in). */
  value: number | null
  line: string
  /** The list the card counts, opened on the story at the same place. */
  screen: OutcomeList
  /** The first, most prominent card. */
  lead?: boolean
  /** A county's row: never a link, whatever its number (#3068). */
  plain?: boolean
}

/** Only the Data Center Story is drawn on its own page; every other topic is a topic story (App.tsx, #1133). */
const isDataCenterStory = (topic: string) => topic === 'data-centers'

/**
 * #2594: the story screen that lists what a card counts, or null where the story has no such list (the Data Center Story has
 * no ballot screen; the sites are the map's own layer, never a page). News is the Overview's "In the news" block.
 */
function listScreen(topic: string, list: OutcomeList): { screen: string; hash?: string } | null {
  const dc = isDataCenterStory(topic)
  switch (list) {
    case 'meetings':
      return { screen: dc ? 'meetings' : 'said' }
    case 'votes':
      return { screen: 'outcomes' }
    case 'upcoming':
      return { screen: 'upcoming' }
    case 'bills':
      // The Data Center Story lists its open bills on its Coming up screen; topic stories have a State bills screen.
      return { screen: dc ? 'upcoming' : 'bills' }
    case 'ballot':
      return dc ? null : { screen: 'ballot' }
    case 'news':
      return { screen: 'overview', hash: 'news' }
    case 'locations':
      return null
  }
}

/** `/stories/<topic>?state=GA&city=…&screen=said`: the story at the home page's place, on the screen listing what a card counts. */
export function outcomeCardHref(topic: string, scope: { stateCode: string | null; city: string | null }, list: OutcomeList): string | null {
  const target = listScreen(topic, list)
  if (!target) return null
  const q = new URLSearchParams()
  if (scope.stateCode) q.set('state', scope.stateCode)
  if (scope.stateCode && scope.city) q.set('city', scope.city)
  q.set('screen', target.screen)
  return `/stories/${encodeURIComponent(topic)}?${q.toString()}${target.hash ? `#${target.hash}` : ''}`
}

/** #2594: a card links only when it counts something real: 0 or "—" (loading, unavailable) is plain text. */
export function rowIsLink(card: Pick<OutcomeCard, 'value' | 'plain'>): boolean {
  return !card.plain && card.value != null && card.value > 0
}

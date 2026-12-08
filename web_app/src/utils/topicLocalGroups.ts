// Local groups on a topic (#2235): the story screen's availability, scope wording and grouping by state.
import type { LocalGroup, TopicLocalGroupsResponse } from '../api/topicLocalGroups'

type LoadState = 'loading' | 'error' | 'ready'

/** The one story that carries this screen (DeFlock's list is about Flock cameras). */
export const LOCAL_GROUPS_TOPIC = 'license-plate-readers'

/** 'absent' for every other story, so the screen is left out without a note. */
export function localGroupsAvailability(
  topic: string,
  load: LoadState,
  data?: TopicLocalGroupsResponse | null,
): 'absent' | 'loading' | 'error' | 'ready' | 'empty' {
  if (topic !== LOCAL_GROUPS_TOPIC) return 'absent'
  if (load === 'loading') return 'loading'
  if (load === 'error') return 'error'
  if (!data || data.available === false) return 'absent' // the list is not published yet: no screen, no claim
  return 'ready' // an empty place still shows the screen, saying so
}

const placeOf = (d: Pick<TopicLocalGroupsResponse, 'city' | 'state'>): string =>
  d.city && d.state ? `${d.city}, ${d.state}` : (d.state ?? 'the U.S.')

/** The place the list is for, matching what it holds: "in Birmingham, Alabama", "in Alabama", "across the U.S.". */
export function localGroupsScopeLabel(d: Pick<TopicLocalGroupsResponse, 'scope' | 'city' | 'state'>): string {
  if (d.scope === 'city' && d.city && d.state) return `in ${d.city}, ${d.state}`
  if (d.scope === 'state' && d.state) return `in ${d.state}`
  return 'across the U.S.'
}

/** Said when the list fell back from the asked city to its state; null when it did not. */
export function localGroupsFallbackNote(d: Pick<TopicLocalGroupsResponse, 'scope' | 'city' | 'state' | 'total'>): string | null {
  if (!d.city || d.scope === 'city' || d.scope !== 'state' || !d.state || d.total <= 0) return null
  return `No group is listed for ${d.city}, ${d.state}; showing the groups in ${d.state}.`
}

/** "No local group is listed for Alabama yet." Names the place the answer covers, the same one the scope label
 * names: a city that fell back to an empty state reads as the state, so the label and the text agree. */
export function localGroupsEmptyText(d: Pick<TopicLocalGroupsResponse, 'scope' | 'city' | 'state'>): string {
  const place = d.scope === 'city' ? placeOf(d) : d.scope === 'state' && d.state ? d.state : 'the U.S.'
  return `No local group is listed for ${place} yet.`
}

const KIND_LABELS: Record<string, string> = {
  instagram: 'Instagram',
  facebook: 'Facebook',
  discord: 'Discord',
  linktree: 'Linktree',
  x: 'X',
  bluesky: 'Bluesky',
  reddit: 'Reddit',
  website: 'Website',
}

export const linkKindLabel = (kind: string | null): string => (kind ? (KIND_LABELS[kind] ?? 'Website') : 'Website')

export interface LocalGroupSection {
  label: string
  groups: LocalGroup[]
}

/** Groups under their state (or region), in the order the API gave them (US first, then elsewhere). */
export function groupsByState(list: LocalGroup[]): LocalGroupSection[] {
  const sections = new Map<string, LocalGroupSection>()
  for (const g of list) {
    const label = g.state ?? g.state_code ?? 'Elsewhere'
    const section = sections.get(label) ?? { label, groups: [] }
    section.groups.push(g)
    sections.set(label, section)
  }
  return [...sections.values()]
}

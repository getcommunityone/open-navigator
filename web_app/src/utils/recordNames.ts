// One name per kind of record (#1696). The Data Center Story's screens and the /data-centers page's sections show the same
// records, so both read their names and anchors from here and cannot drift. A screen id absent from the table has no section
// on /data-centers (Overview, Nonprofits, What happened, Who spoke up, Concerns, Decisions, Over time, Your answer).

export type RecordKind = 'upcoming' | 'jobs' | 'meetings' | 'agendas' | 'sites' | 'projects' | 'gatherings'

export interface RecordName {
  /** The name a reader sees: the story's screen title and progress label, and the /data-centers section heading. */
  name: string
  /** The id of the section's heading on /data-centers; the link's hash. */
  anchor: string
}

export const RECORD_NAMES: Record<RecordKind, RecordName> = {
  upcoming: { name: 'Hearings coming up', anchor: 'hearings-heading' },
  jobs: { name: 'Jobs promised', anchor: 'jobs-promised-heading' },
  meetings: { name: 'Said in meetings', anchor: 'mentions-heading' },
  agendas: { name: 'On the agenda', anchor: 'agenda-heading' },
  sites: { name: 'Sites', anchor: 'sites-heading' },
  projects: { name: 'Projects', anchor: 'projects-heading' },
  gatherings: { name: 'Company meetings', anchor: 'community-events-heading' },
}

export function recordKind(screenId: string): RecordKind | null {
  return Object.prototype.hasOwnProperty.call(RECORD_NAMES, screenId) ? (screenId as RecordKind) : null
}

/** The shared name of a record kind; the story's screen id is the key. */
export function recordName(kind: RecordKind): string {
  return RECORD_NAMES[kind].name
}

/** `/data-centers?state=<code>&city=<name>#<section>-heading`, keeping the story's place; null for a screen with no section. */
export function recordLink(screenId: string, scope: { stateCode?: string; city?: string | null }): string | null {
  const kind = recordKind(screenId)
  if (!kind) return null
  // The same query dataStory's scopeQuery builds; not imported, since dataStory reads these names while it loads.
  const q = new URLSearchParams()
  if (scope.stateCode) {
    q.set('state', scope.stateCode)
    if (scope.city) q.set('city', scope.city)
  }
  const qs = q.toString()
  return `/data-centers${qs ? `?${qs}` : ''}#${RECORD_NAMES[kind].anchor}`
}

/** What a story screen's frame needs to link to its section, or null when the records page has none. */
export function recordFor(screenId: string, scope: { stateCode?: string; city?: string | null }): { to: string; name: string } | null {
  const kind = recordKind(screenId)
  const to = recordLink(screenId, scope)
  return kind && to ? { to, name: RECORD_NAMES[kind].name } : null
}

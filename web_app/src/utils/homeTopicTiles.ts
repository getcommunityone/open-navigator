// The home Browse topics tiles (#1133): which are live, which are guides, which are honestly "coming soon". A tile goes
// live when the topic catalog (`GET /api/topics`) has a curated topic for it with linked meetings, so a topic added later
// goes live with no code change. Pure, so the rule is tested without rendering.
import type { TopicSummary } from '../api/topics'
import { PLAIN_NAMES } from './plainNames'
import { STORIES } from './dataStory'
import { isLiveTopic } from './topicStories'

export type TileStatus = 'live' | 'guide' | 'soon'

export interface TileDecor {
  key: string
  title: string
  blurb: string
  /** Which curated topic makes this tile live: matched on the topic's query slug or name. */
  match?: (t: Pick<TopicSummary, 'query_id' | 'name'>) => boolean
  /** The curated topic whose companies it shows (#1052); absent when none are tracked. */
  companies?: string
  /** Its caption key (utils/storyCaption `CAPTION_COPY`), when it is not the story slug. */
  caption?: string
  /** A published guide the tile links to instead of a story. */
  guide?: string
}

export interface Tile extends TileDecor {
  status: TileStatus
  /** The story it selects (`/stories/<story>`), when live. */
  story?: string
  /** The caption key to read for the page's scope. */
  captionKey: string
}

const slug = (s: string) => (t: Pick<TopicSummary, 'query_id' | 'name'>) => t.query_id === s

/**
 * The owner's order (#1013, #1025): data centers first, then the live curated topics we have copy for, then any other
 * live curated topic (most meetings first), then coming-soon topics (#4567: never ahead of a topic with meetings), then
 * the guides. Flock and license plate readers share one topic (100004), so they are one tile.
 */
export const TILE_DECOR: TileDecor[] = [
  { key: 'dc', title: 'Data centers', blurb: 'Public comments, the sites and projects, and what was decided.', match: slug('data-centers'), companies: 'data-centers', caption: 'data-centers' },
  { key: 'str', title: 'Short-term rentals', blurb: 'Airbnb, VRBO and vacation rentals, in the words said at meetings.', match: slug('short-term-rentals'), companies: 'short-term-rentals', caption: 'short-term-rentals' },
  { key: 'lpr', title: PLAIN_NAMES.lpr, blurb: 'Flock Safety cameras, automated plate readers and the contracts behind them.', match: slug('license-plate-readers'), companies: 'license-plate-readers', caption: 'license-plate-readers' },
  { key: 'guns', title: 'Firearms', blurb: 'Firearm rules, gun shows and ranges, and gunshot detection, as councils weigh them.', match: slug('guns'), companies: 'guns', caption: 'guns' },
  { key: 'pickleball', title: 'Pickleball', blurb: 'Courts, noise and new venues, as councils and parks boards weigh them.', match: slug('pickleball'), caption: 'pickleball' },
  {
    key: 'bike',
    title: 'Bike lanes',
    blurb: 'Bike lanes and paths, as councils weigh them.',
    match: (t) => /\bbike|bicycl/i.test(`${t.query_id ?? ''} ${t.name}`),
    caption: 'bike-lanes',
  },
  { key: 'fluoride', title: 'Water fluoridation', blurb: 'Whether to keep fluoride in the water, as councils and water boards weigh it.', match: slug('water-fluoridation'), caption: 'water-fluoridation' },
]

/**
 * Copy for curated topics that get a tile only once they have meetings (#1128, #1131, #1132). Unlike TILE_DECOR, a topic here never
 * shows a "coming soon" tile: with no meetings it has no tile at all. Tiles that share a `group` sit together, the
 * group placed by its busiest topic. Keyed by query slug; the tile key stays `topic-<slug>`.
 */
export const LIVE_TOPIC_DECOR: Record<string, { blurb: string; group?: string }> = {
  // Crime and safety (#1128).
  'violent-crime': { group: 'crime-and-safety', blurb: 'Homicides, assaults, robberies and crime rates, as councils and police report them.' },
  'theft-and-break-ins': { group: 'crime-and-safety', blurb: 'Car break-ins, catalytic converters and retail theft, as councils and police report them.' },
  'drugs-and-overdoses': { group: 'crime-and-safety', blurb: 'Fentanyl, opioid settlement money and naloxone, as councils weigh them.' },
  'traffic-safety': { group: 'crime-and-safety', blurb: 'Speed limits, traffic calming and red-light cameras, as councils weigh them.' },
  'police-staffing': { group: 'crime-and-safety', blurb: 'Police budgets, hiring, overtime and union contracts, as councils weigh them.' },
  'youth-crime': { group: 'crime-and-safety', blurb: 'Juvenile justice, curfew ordinances and gang violence, as councils weigh them.' },
  'domestic-violence': { group: 'crime-and-safety', blurb: 'Protective orders, shelters and response programs, as councils and police report them.' },
  'school-safety': { group: 'crime-and-safety', blurb: 'School resource officers, security and lockdown drills, as boards and councils weigh them.' },
  'fire-and-ems': { group: 'crime-and-safety', blurb: 'Ambulance service, new fire stations and EMS staffing, as councils weigh them.' },
  // Community topics (#1131, #1132): policy and places only, never a person's status.
  'parks-funding': { group: 'community', blurb: 'Park bonds and levies, playgrounds, splash pads and recreation centers, as councils weigh them.' },
  'animal-shelters': { group: 'community', blurb: 'Animal control, shelter contracts and spay and neuter programs, as councils weigh them.' },
  'homelessness-and-shelters': { group: 'community', blurb: 'Homeless shelters, encampments and warming centers, as councils weigh them.' },
  'access-to-health-care': { group: 'community', blurb: 'Clinics and hospitals, dental and oral health, mental health and addiction treatment, as councils weigh them.' },
  'jobs-and-workforce': { group: 'community', blurb: 'Job training, AI reskilling, new jobs from projects like data centers, and chambers of commerce, as councils weigh them.' },
  'entertainment': { group: 'community', blurb: 'Public money for ballparks, pickleball courts, concerts and festivals, plus libraries, pools and public art, as councils weigh them.' },
  'immigration-and-sanctuary': { group: 'community', blurb: 'Sanctuary policies, cooperation with ICE and migrant shelters, as councils debate them.' },
}

export const GUIDE_DECOR: TileDecor[] = [
  // Guides, not meeting stories (#1078, #1079). Insurance stays "coming soon" until #1079 has real data.
  { key: 'nonprofit', title: 'Starting a nonprofit', blurb: 'Every step, filing and fee to start one, with the official source for each.', caption: 'starting-a-nonprofit', guide: '/guides/starting-a-nonprofit' },
  { key: 'insurance', title: 'Insurance shopping', blurb: 'Are you paying too much? What regulators publish, made simple.', caption: 'insurance' },
]

/** The tiles for the catalog. With no catalog (loading or failed) every meeting tile reads "coming soon" except data centers. */
export function buildTiles(topics: TopicSummary[] | null | undefined): Tile[] {
  const live = (topics ?? []).filter(isLiveTopic)
  const used = new Set<string>()
  const tiles: Tile[] = TILE_DECOR.map((d) => {
    const t = live.find((x) => d.match?.(x) && !used.has(x.query_id!))
    if (t) used.add(t.query_id!)
    // Data centers is a registry story (DataStory): live even before the catalog answers.
    const story = t?.query_id ?? (d.key === 'dc' && STORIES['data-centers'] ? 'data-centers' : undefined)
    return { ...d, status: story ? 'live' : 'soon', story, captionKey: d.caption ?? story ?? d.key }
  })
  // Any other live curated topic gets a plain tile of its own (#1128, #1131, #1132 add them).
  const rest = live.filter((t) => !used.has(t.query_id!) && !tiles.some((x) => x.story === t.query_id))
  const count = (t: TopicSummary) => t.meeting_count ?? 0
  // A grouped topic sorts at its group's busiest count, so the group's tiles stay adjacent (#1128).
  const groupOf = (t: TopicSummary) => LIVE_TOPIC_DECOR[t.query_id!]?.group
  const groupTop = new Map<string, number>()
  for (const t of rest) {
    const g = groupOf(t)
    if (g) groupTop.set(g, Math.max(groupTop.get(g) ?? 0, count(t)))
  }
  const rank = (t: TopicSummary) => {
    const g = groupOf(t)
    return g ? groupTop.get(g)! : count(t)
  }
  const extra = rest
    .sort((a, b) => rank(b) - rank(a) || (groupOf(a) ?? '').localeCompare(groupOf(b) ?? '') || count(b) - count(a) || a.name.localeCompare(b.name))
    .map<Tile>((t) => ({
      key: `topic-${t.query_id}`,
      title: t.name,
      blurb: LIVE_TOPIC_DECOR[t.query_id!]?.blurb ?? `What local meetings said about ${t.name.toLowerCase()}, in their own words.`,
      status: 'live',
      story: t.query_id!,
      captionKey: t.query_id!,
    }))
  const guides = GUIDE_DECOR.map<Tile>((d) => ({ ...d, status: d.guide ? 'guide' : 'soon', captionKey: d.caption ?? d.key }))
  // Coming-soon tiles go after every live one (#4567), so a topic with no meetings never sits ahead of one with them.
  return [...tiles.filter((t) => t.status === 'live'), ...extra, ...tiles.filter((t) => t.status !== 'live'), ...guides]
}

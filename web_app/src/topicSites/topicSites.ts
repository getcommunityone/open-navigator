// Topic sites (#5254): a topic's own small site, with a front page and a menu, at the address its story has today
// (/stories/data-centers). Each page draws screens the story already has, so a number is the same in both.
import { stateSlug, storyHref } from '../utils/storyPath'
import type { HelpTag } from '../api/homelessResources'

/**
 * THE SWITCH. The topics whose site is on for everyone. Empty: every topic opens its story, as before. To turn one on, add
 * its slug here ('data-centers'), or build with VITE_TOPIC_SITES=data-centers (a comma list, or `all`).
 */
const ON_BY_DEFAULT: readonly string[] = []

/** What a page shows besides the story's screens (`components/topic-site/TopicSitePage.tsx`). */
export type SiteExtra = 'town' | 'news' | 'who-decides' | 'state' | 'rental-rules' | 'crashes' | 'crash-streets' | 'help' | 'events' | 'decision-search' | 'care-near' | 'care-paying' | 'care-before' | 'job-centers' | 'layoff'

export interface SiteSection {
  /** The `?section=` value. */
  id: string
  /** The menu's word. The town page's is replaced by the reader's town once we know it. */
  label: string
  /** The page's heading. */
  title: string
  /** The story's screens the page shows, in order. */
  screens: readonly string[]
  extra?: SiteExtra
  /** The front page tile's line, for a page whose first screen has no finding to give. */
  line?: string
  /** The menu names the reader's own town or state here, once we know it. */
  names?: 'town' | 'state'
  /**
   * The page needs a town. `asked` always speaks for the town in the address; `counted` needs enough meetings there for the
   * story to count the town on its own, and says so when there are too few.
   */
  town?: 'asked' | 'counted'
  /** The kind of help listed on a `help` page. */
  help?: HelpTag
  /** The words a `decision-search` page looks for in local decisions, as the reader would type them in Search. */
  search?: { q: string; what: string }
  /** The map layer the page opens on (`?layer=`); the reader can change it. */
  layer?: string
  /** Always opens at national scope, dropping any state or city from the link and page view (#5303). */
  national?: true
}

export interface TopicSite {
  slug: string
  /** As a name: "Data centers". */
  name: string
  /** In a sentence: "data centers". */
  subject: string
  topicId: number
  /** Two of the topic's words, for the ⓘ on the town page. */
  words: string
  sections: readonly SiteSection[]
}

/** The site page a reader is on; `section` is null on the front page. */
export interface ActiveSite {
  site: TopicSite
  section: SiteSection | null
}

export const TOPIC_SITES: Record<string, TopicSite> = {
  'data-centers': {
    slug: 'data-centers',
    name: 'Data centers',
    subject: 'data centers',
    topicId: 100001,
    words: '"data center" or "data centers"',
    sections: [
      { id: 'decisions', label: 'Decisions', title: 'Decisions on data centers', screens: ['decisions', 'agendas'] },
      { id: 'town', label: 'Your town', title: 'Data centers in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'latest', label: 'Latest', title: 'The latest on data centers', screens: ['meetings'], extra: 'news', line: 'News stories and the newest meetings where it came up.' },
      { id: 'map', label: 'Map', title: 'Where data centers came up', screens: ['overview'], line: 'See it on the map, by state and county.' },
      { id: 'sites', label: 'The sites', title: 'The data center sites', screens: ['sites', 'over-time', 'projects', 'jobs'] },
      { id: 'outcomes', label: 'What happened', title: 'What happened after the meetings', screens: ['outcomes'] },
      { id: 'voices', label: 'What people say', title: 'What people say about data centers', screens: ['voices', 'concerns'] },
      { id: 'calendar', label: 'Calendar', title: 'Coming up on data centers', screens: ['upcoming', 'gatherings'] },
      { id: 'who-decides', label: 'Who decides', title: 'Who decides on data centers', screens: [], extra: 'who-decides', line: 'The council and boards in your town, and who sits on them.' },
    ],
  },
  'license-plate-readers': {
    slug: 'license-plate-readers',
    name: 'License plate cameras',
    subject: 'license plate cameras',
    topicId: 100004,
    words: '"license plate reader" or "Flock camera"',
    sections: [
      { id: 'state', label: 'Check your state', title: 'License plate cameras in your state', screens: [], extra: 'state', line: 'Cameras on the map, local votes and state bills, for your state.' },
      { id: 'town', label: 'Your town', title: 'License plate cameras in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'ask', label: 'Ask your town', title: 'Ask your town about license plate cameras', screens: ['next-steps'], town: 'asked', line: 'Who to contact in your town, and the next meetings.' },
      { id: 'votes', label: 'Votes', title: 'Local votes on license plate cameras', screens: ['actions', 'decided'] },
      { id: 'map', label: 'Camera map', title: 'Where the cameras are', screens: ['overview'], layer: 'cameras', line: 'Cameras that volunteers have put on the map.' },
      { id: 'outcomes', label: 'What happened', title: 'What happened after the meetings', screens: ['outcomes'] },
      { id: 'laws', label: 'State laws', title: 'State bills on license plate cameras', screens: ['bills', 'ballot'] },
      { id: 'file', label: 'One town’s file', title: 'One town’s file on license plate cameras', screens: ['timeline', 'said', 'decided'], town: 'counted', line: 'Pick a town and read its whole record: every year, what was said and what was decided.' },
    ],
  },
  'short-term-rentals': {
    slug: 'short-term-rentals',
    name: 'Short-term rentals',
    subject: 'short-term rentals',
    topicId: 100003,
    words: '"short-term rental" or "Airbnb"',
    sections: [
      { id: 'rules', label: 'The rules', title: 'Where short-term rentals are allowed', screens: [], extra: 'rental-rules', line: 'What a town’s own law says, area by area, where we have read it.' },
      { id: 'town', label: 'Your town', title: 'Short-term rentals in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'state', label: 'Your state', title: 'Short-term rentals in your state', screens: [], extra: 'state', names: 'state', line: 'Meetings, local votes and state bills, for one state.' },
      { id: 'others', label: 'Other states', title: 'Short-term rentals, state by state', screens: ['overview'], line: 'See on the map where it came up.', national: true },
      { id: 'outcomes', label: 'What happened', title: 'What happened after the meetings', screens: ['outcomes', 'actions', 'decided'] },
      { id: 'laws', label: 'State laws', title: 'State bills on short-term rentals', screens: ['bills', 'ballot'] },
      { id: 'voices', label: 'Hosts and neighbors', title: 'What people said at the meetings', screens: ['positions', 'said', 'companies'] },
    ],
  },
  'traffic-safety': {
    slug: 'traffic-safety',
    name: 'Traffic safety',
    subject: 'traffic safety',
    topicId: 100010,
    words: '"traffic safety" or "speed limit"',
    // "What works" is left out: we have no source for it.
    sections: [
      { id: 'safe', label: 'How safe is it?', title: 'How safe are the roads?', screens: [], extra: 'crashes', line: 'Deadly crashes on record, for the country and each state.' },
      { id: 'town', label: 'Your town', title: 'Traffic safety in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'map', label: 'Crash map', title: 'Where deadly crashes happened', screens: ['overview'], layer: 'crashes', line: 'Every deadly crash with a location, from the federal record.' },
      { id: 'fixes', label: 'Fixes', title: 'What local bodies decided', screens: ['actions', 'decided'] },
      { id: 'street', label: 'One street', title: 'Deadly crashes, street by street', screens: [], extra: 'crash-streets', town: 'asked', line: 'Pick a town, then a street, to see its deadly crashes.' },
      { id: 'state', label: 'Your state', title: 'Traffic safety in your state', screens: [], extra: 'state', names: 'state', line: 'Deadly crashes, meetings, local votes and state bills, for one state.' },
      { id: 'concern', label: 'Raise a concern', title: 'Raise a concern about a street', screens: ['next-steps'], town: 'asked', line: 'Who to contact in your town, and the next meetings.' },
    ],
  },
  'homelessness-and-shelters': {
    slug: 'homelessness-and-shelters',
    name: 'Homelessness and shelters',
    subject: 'homelessness and shelters',
    topicId: 100018,
    words: '"homeless" or "shelter"',
    // "Rent" is left out: we have no source for rent help.
    sections: [
      { id: 'shelter', label: 'Shelter tonight', title: 'Find shelter tonight', screens: [], extra: 'help', help: 'shelter', town: 'asked', line: 'Call 211 any time, or see the shelters listed in your town.' },
      { id: 'shelters', label: 'Shelters', title: 'Where the shelters are', screens: ['overview'], layer: 'shelters', line: 'Shelters on the map. Any that keep their location private are left out.' },
      { id: 'food', label: 'Food', title: 'Find food', screens: [], extra: 'help', help: 'food_pantry', town: 'asked', line: 'Food pantries and food banks listed in your town.' },
      { id: 'housing', label: 'Housing', title: 'Find longer-term housing', screens: [], extra: 'help', help: 'transitional_housing', town: 'asked', line: 'Transitional housing, and the local office for homelessness help.' },
      { id: 'help', label: 'How to help', title: 'Nonprofits working on homelessness', screens: ['nonprofits'] },
      { id: 'town', label: 'Your town', title: 'Homelessness and shelters in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'decisions', label: 'Local decisions', title: 'What local bodies decided', screens: ['decided', 'actions'] },
      { id: 'state', label: 'Your state', title: 'Homelessness and shelters in your state', screens: [], extra: 'state', names: 'state', line: 'Shelters, meetings, local votes and state bills, for one state.' },
      { id: 'conferences', label: 'Conferences', title: 'Conferences on homelessness and housing', screens: ['conferences'] },
    ],
  },
  entertainment: {
    slug: 'entertainment',
    name: 'Entertainment',
    subject: 'entertainment',
    topicId: 100146,
    words: '"festival" or "ballpark"',
    // "Park passes" is left out: we have no source for it.
    sections: [
      { id: 'town', label: 'Your town', title: 'Entertainment in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'go', label: 'Places to go', title: 'Things to do', screens: [], extra: 'events', town: 'asked', line: 'Shows, festivals and other events coming up in your town.' },
      { id: 'places', label: 'Parks and places', title: 'Parks, venues and stadiums', screens: ['overview'], layer: 'venues', line: 'Music venues, arenas and parks on the map.' },
      { id: 'funding', label: 'Funding', title: 'Public money for ballparks, courts and events', screens: ['positions', 'ballot'], line: 'What people said about spending public money on it, and what voters decided.' },
      { id: 'state', label: 'Your state', title: 'Entertainment in your state', screens: [], extra: 'state', names: 'state', line: 'Parks and venues, meetings, local votes and state bills, for one state.' },
      { id: 'festivals', label: 'Festival decisions', title: 'What local bodies decided about festivals', screens: [], extra: 'decision-search', search: { q: 'festival', what: 'festivals' }, line: 'Local decisions that name a festival, newest first.' },
    ],
  },
  'access-to-health-care': {
    slug: 'access-to-health-care',
    name: 'Access to health care',
    subject: 'access to health care',
    topicId: 100144,
    words: '"health care" or "clinic"',
    // "Upcoming clinics" is left out: it has no source yet.
    sections: [
      { id: 'map', label: 'Care map', title: 'Where to get care', screens: ['overview'], layer: 'health', line: 'Health centers and hospitals on the map.' },
      { id: 'care', label: 'Other ways to get care', title: 'Other ways to get care', screens: [], extra: 'care-near', line: 'Find the health centers nearest a ZIP code, and how to call them.' },
      { id: 'paying', label: 'Paying for care', title: 'Help paying for care', screens: [], extra: 'care-paying', line: 'Clinics that charge what you can pay, and free medicine programs.' },
      { id: 'before', label: 'Before you go', title: 'Before you go', screens: [], extra: 'care-before', town: 'asked', line: 'Check a wait or book a visit, where a hospital or clinic posts a link.' },
      { id: 'meetings', label: 'Public meetings', title: 'What was said about health care in public meetings', screens: ['said', 'upcoming'] },
    ],
  },
  'jobs-and-workforce': {
    slug: 'jobs-and-workforce',
    name: 'Jobs and workforce',
    subject: 'jobs and workforce',
    topicId: 100145,
    words: '"job training" or "workforce"',
    // "Layoff notices" is left out: it has no source yet. We list no job openings.
    sections: [
      { id: 'services', label: 'Job services', title: 'Free help finding a job', screens: [], extra: 'job-centers', town: 'asked', line: 'The job centers nearest your town, with phone numbers.' },
      { id: 'centers', label: 'Job centers', title: 'Where the job centers are', screens: ['overview'], layer: 'jobs', line: 'American Job Centers on the map.' },
      { id: 'layoff', label: 'After a layoff', title: 'After a layoff', screens: [], extra: 'layoff', line: 'Where to file for unemployment in your state, and who can help.' },
      { id: 'town', label: 'Your town', title: 'Jobs and workforce in your town', screens: [], extra: 'town', names: 'town' },
      { id: 'incentives', label: 'Tax incentives', title: 'What local bodies decided about tax incentives', screens: [], extra: 'decision-search', search: { q: '"tax incentive" or "tax abatement"', what: 'a tax incentive or tax abatement' }, line: 'Local decisions that name a tax incentive or abatement, newest first.' },
      { id: 'decisions', label: 'More decisions', title: 'More local decisions on jobs', screens: ['decided', 'actions'] },
      { id: 'laws', label: 'State laws', title: 'State bills on jobs and workforce', screens: ['bills', 'ballot'] },
    ],
  },
}

/** Whether a topic's site is on. `setting` is the build's VITE_TOPIC_SITES. */
export function siteIsOn(slug: string, setting: string | undefined = import.meta.env.VITE_TOPIC_SITES): boolean {
  if (!TOPIC_SITES[slug]) return false
  const named = (setting ?? '').split(',').map((s) => s.trim()).filter(Boolean)
  return ON_BY_DEFAULT.includes(slug) || named.includes(slug) || named.includes('all')
}

/**
 * The site page an address opens, or null for the story. A link with `?screen=` always opens the story, on that screen, so
 * every link made before the site existed still works. An unknown `?section=` opens the front page.
 */
export function activeSite(slug: string, sp: Pick<URLSearchParams, 'get'>, setting?: string): ActiveSite | null {
  if (!siteIsOn(slug, setting) || sp.get('screen')) return null
  const site = TOPIC_SITES[slug]!
  return { site, section: site.sections.find((s) => s.id === sp.get('section')) ?? null }
}

export interface SitePlace {
  stateCode?: string | null
  city?: string | null
}

/** Whether a page requires or centers on a town (menu names it or the page asks for one). */
export function sectionNeedsTown(s: SiteSection | null | undefined): boolean {
  return Boolean(
    s &&
      (s.names === 'town' ||
        Boolean(s.town) ||
        s.extra === 'town' ||
        s.extra === 'who-decides' ||
        s.extra === 'crash-streets' ||
        s.extra === 'events' ||
        s.extra === 'job-centers'),
  )
}

/**
 * The town a site page or menu link should use (#5303): the city in the address, else the reader's saved town when the
 * section uses a town (and either names it directly or has no conflicting state in the address).
 */
export function resolveSectionTown(
  section: SiteSection | null | undefined,
  asked: SitePlace,
  saved: { stateCode: string; city: string } | null,
): { stateCode: string; city: string } | null {
  if (asked.stateCode && asked.city) return { stateCode: asked.stateCode, city: asked.city }
  if (!saved?.stateCode || !saved?.city) return null
  if (section?.names === 'town' || section?.extra === 'town') return saved
  if (sectionNeedsTown(section) && (!asked.stateCode || asked.stateCode === saved.stateCode)) return saved
  return null
}

/** A site page's address, keeping the place (unless the section is always national). No section is the front page. */
export function siteHref(slug: string, sectionId: string | null, place: SitePlace): string {
  const sec = TOPIC_SITES[slug]?.sections.find((s) => s.id === sectionId)
  const q = new URLSearchParams()
  if (!sec?.national && place.city && stateSlug(place.stateCode)) q.set('city', place.city)
  if (sectionId) q.set('section', sectionId)
  if (sec?.layer) q.set('layer', sec.layer)
  return storyHref(slug, sec?.national ? null : place.stateCode, q)
}

/** The page that shows one of the story's screens, or null when none does (the story has it). */
export function sectionOfScreen(site: TopicSite, screenId: string): SiteSection | null {
  return site.sections.find((s) => s.screens.includes(screenId)) ?? null
}

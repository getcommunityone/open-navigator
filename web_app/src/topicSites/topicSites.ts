// Topic sites (#5254): a topic's own small site, with a front page and a menu, at the address its story has today
// (/stories/data-centers). Each page draws screens the story already has, so a number is the same in both.
import { stateSlug, storyHref } from '../utils/storyPath'

/**
 * THE SWITCH. The topics whose site is on for everyone. Empty: every topic opens its story, as before. To turn one on, add
 * its slug here ('data-centers'), or build with VITE_TOPIC_SITES=data-centers (a comma list, or `all`).
 */
const ON_BY_DEFAULT: readonly string[] = []

export interface SiteSection {
  /** The `?section=` value. */
  id: string
  /** The menu's word. The town page's is replaced by the reader's town once we know it. */
  label: string
  /** The page's heading. */
  title: string
  /** The story's screens the page shows, in order. */
  screens: readonly string[]
  /** What the page shows besides the story's screens. */
  extra?: 'town' | 'news' | 'who-decides'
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
      { id: 'town', label: 'Your town', title: 'Data centers in your town', screens: [], extra: 'town' },
      { id: 'latest', label: 'Latest', title: 'The latest on data centers', screens: ['meetings'], extra: 'news' },
      { id: 'map', label: 'Map', title: 'Where data centers came up', screens: ['overview'] },
      { id: 'sites', label: 'The sites', title: 'The data center sites', screens: ['sites', 'over-time', 'projects', 'jobs'] },
      { id: 'outcomes', label: 'What happened', title: 'What happened after the meetings', screens: ['outcomes'] },
      { id: 'voices', label: 'What people say', title: 'What people say about data centers', screens: ['voices', 'concerns'] },
      { id: 'calendar', label: 'Calendar', title: 'Coming up on data centers', screens: ['upcoming', 'gatherings'] },
      { id: 'who-decides', label: 'Who decides', title: 'Who decides on data centers', screens: [], extra: 'who-decides' },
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

/** A site page's address, keeping the place. No section is the front page. */
export function siteHref(slug: string, sectionId: string | null, place: SitePlace): string {
  const q = new URLSearchParams()
  if (place.city && stateSlug(place.stateCode)) q.set('city', place.city)
  if (sectionId) q.set('section', sectionId)
  return storyHref(slug, place.stateCode, q)
}

/** The page that shows one of the story's screens, or null when none does (the story has it). */
export function sectionOfScreen(site: TopicSite, screenId: string): SiteSection | null {
  return site.sections.find((s) => s.screens.includes(screenId)) ?? null
}

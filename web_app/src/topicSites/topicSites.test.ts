import { describe, expect, it } from 'vitest'
import { TOPIC_STORY_SCREENS } from '../utils/topicStoryScreens'
import { DATA_CENTER_STORY } from '../utils/dataStory'
import { buildStoryShareUrl } from '../lib/storyShareUrl'
import { TOPIC_SITES, activeSite, resolveSectionTown, sectionOfScreen, siteHref, siteIsOn } from './topicSites'

const ON = 'data-centers'
const q = (s: string) => new URLSearchParams(s)

describe('the switch (#5254)', () => {
  it('is off for every topic by default', () => {
    for (const slug of Object.keys(TOPIC_SITES)) expect(siteIsOn(slug, undefined)).toBe(false)
    expect(activeSite('data-centers', q(''), '')).toBeNull()
  })
  it('turns on the topics it names, or all, and never one with no site', () => {
    expect(siteIsOn('data-centers', 'guns, data-centers')).toBe(true)
    expect(siteIsOn('data-centers', 'guns')).toBe(false)
    expect(siteIsOn('data-centers', 'all')).toBe(true)
    expect(siteIsOn('guns', 'all')).toBe(false)
  })
})

describe('old links', () => {
  it('any link to a screen opens the story, even with the site on', () => {
    expect(activeSite('data-centers', q('screen=sites'), ON)).toBeNull()
    expect(activeSite('data-centers', q('screen=3&section=map'), ON)).toBeNull()
  })
  it('a link with only a place, or an unknown page, opens the front page', () => {
    expect(activeSite('data-centers', q('state=AL&city=Tuscaloosa'), ON)?.section).toBeNull()
    expect(activeSite('data-centers', q('section=nope'), ON)?.section).toBeNull()
  })
})

describe('the data centers menu', () => {
  const site = TOPIC_SITES['data-centers']!
  it('has the pages the owner asked for, in order', () => {
    expect(site.sections.map((s) => s.label)).toEqual(['Decisions', 'Your town', 'Latest', 'Map', 'The sites', 'What happened', 'What people say', 'Calendar', 'Who decides'])
  })
  it('names only screens the story has, each on one page', () => {
    const story = DATA_CENTER_STORY.map((s) => s.id as string)
    const used = site.sections.flatMap((s) => s.screens)
    for (const id of used) expect(story).toContain(id)
    expect(new Set(used).size).toBe(used.length)
    expect(sectionOfScreen(site, 'voices')?.id).toBe('voices')
    expect(sectionOfScreen(site, 'nonprofits')).toBeNull()
  })
  it('keeps the place in every link, and in a shared one', () => {
    const href = siteHref('data-centers', 'map', { stateCode: 'AL', city: 'Tuscaloosa' })
    expect(href).toBe('/stories/data-centers/alabama?city=Tuscaloosa&section=map')
    expect(siteHref('data-centers', null, {})).toBe('/stories/data-centers')
    expect(buildStoryShareUrl('https://x.test', '/stories/data-centers', '?section=map&utm_source=a')).toBe('https://x.test/stories/data-centers?section=map')
  })
})

describe('the topic stories’ menus', () => {
  const MENUS: Record<string, string[]> = {
    'license-plate-readers': ['Check your state', 'Your town', 'Ask your town', 'Votes', 'Camera map', 'What happened', 'State laws', 'One town’s file'],
    'short-term-rentals': ['The rules', 'Your town', 'Your state', 'Other states', 'What happened', 'State laws', 'Hosts and neighbors'],
    'traffic-safety': ['How safe is it?', 'Your town', 'Crash map', 'Fixes', 'One street', 'Your state', 'Raise a concern'],
    'homelessness-and-shelters': ['Shelter tonight', 'Shelters', 'Food', 'Housing', 'How to help', 'Your town', 'Local decisions', 'Your state', 'Conferences'],
    entertainment: ['Your town', 'Places to go', 'Parks and places', 'Funding', 'Your state', 'Festival decisions'],
    'access-to-health-care': ['Care map', 'Other ways to get care', 'Paying for care', 'Before you go', 'Public meetings'],
    'jobs-and-workforce': ['Job services', 'Job centers', 'After a layoff', 'Your town', 'Tax incentives', 'More decisions', 'State laws'],
  }
  it('have the pages the owner asked for, in order', () => {
    expect(Object.keys(TOPIC_SITES).filter((s) => s !== 'data-centers').sort()).toEqual(Object.keys(MENUS).sort())
    for (const [slug, menu] of Object.entries(MENUS)) expect(TOPIC_SITES[slug]!.sections.map((s) => s.label)).toEqual(menu)
  })
  it('name only screens the story has, and every page has something to show and a line on the front page', () => {
    const story = TOPIC_STORY_SCREENS.map((s) => s.id as string)
    for (const site of Object.values(TOPIC_SITES).filter((s) => s.slug !== 'data-centers')) {
      expect(new Set(site.sections.map((s) => s.id)).size).toBe(site.sections.length)
      for (const s of site.sections) {
        for (const id of s.screens) expect(story).toContain(id)
        expect(Boolean(s.extra) || s.screens.length > 0).toBe(true)
        expect(s.extra === 'town' || Boolean(s.line) || s.screens.length > 0).toBe(true)
      }
    }
  })
  it('open the map on the topic’s own places', () => {
    expect(siteHref('license-plate-readers', 'map', { stateCode: 'AL' })).toBe('/stories/license-plate-readers/alabama?section=map&layer=cameras')
  })
  it('drop state and city on national sections such as short-term rentals Other states', () => {
    expect(siteHref('short-term-rentals', 'others', { stateCode: 'AL', city: 'Tuscaloosa' })).toBe('/stories/short-term-rentals?section=others')
  })
  it('resolveSectionTown honours address city and guards saved town by state', () => {
    const town = TOPIC_SITES['license-plate-readers']!.sections.find((s) => s.id === 'town')!
    const ask = TOPIC_SITES['license-plate-readers']!.sections.find((s) => s.id === 'ask')!
    const map = TOPIC_SITES['license-plate-readers']!.sections.find((s) => s.id === 'map')!
    const saved = { stateCode: 'AL', city: 'Tuscaloosa' }
    expect(resolveSectionTown(town, { stateCode: 'GA', city: 'Atlanta' }, saved)).toEqual({ stateCode: 'GA', city: 'Atlanta' })
    expect(resolveSectionTown(town, {}, saved)).toEqual(saved)
    expect(resolveSectionTown(ask, { stateCode: 'AL' }, saved)).toEqual(saved)
    expect(resolveSectionTown(town, { stateCode: 'GA' }, saved)).toBeNull()
    expect(resolveSectionTown(ask, { stateCode: 'GA' }, saved)).toBeNull()
    expect(resolveSectionTown(town, {}, null)).toBeNull()
    expect(resolveSectionTown(map, {}, saved)).toBeNull()
  })
})

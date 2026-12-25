import { describe, expect, it } from 'vitest'
import { DATA_CENTER_STORY } from '../utils/dataStory'
import { buildStoryShareUrl } from '../lib/storyShareUrl'
import { TOPIC_SITES, activeSite, sectionOfScreen, siteHref, siteIsOn } from './topicSites'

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

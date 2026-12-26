import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import type { EditionDetail, EditionLine } from '../../api/editions'
import type { NewsResponse } from '../../api/news'
import type { PublicSafetyNewsItem } from '../../api/placePublicSafety'
import * as storyPictures from '../../utils/storyPictures'
import * as townFront from '../../utils/townFront'
import { ComingUp } from './TownFrontPage'
import { PublicSafetyNewsSection } from './TownPublicSafety'

const draw = (el: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)

const line = (id: string, title: string, rank: number, overrides: Partial<EditionLine> = {}): EditionLine => ({
  weekly_edition_item_id: id,
  rank_in_section: rank,
  from_jurisdiction_id: 'atlanta_1304000',
  from_name: 'Atlanta, Georgia',
  title,
  summary: null,
  source_kind: 'decision',
  source_id: id,
  source_url: `https://example.org/${id}`,
  start_seconds: null,
  occurred_on: '2026-12-15',
  body_name: 'City Council',
  outcome: 'Approved',
  votes_yes: 5,
  votes_no: 0,
  decision_count: null,
  meeting_count: null,
  ...overrides,
})

const makeEdition = (decisions: EditionLine[], meetings: EditionLine[] = []): EditionDetail => ({
  jurisdiction_id: 'atlanta_1304000',
  display_name: 'Atlanta, Georgia',
  edition_kind: 'place',
  week_start: '2026-12-14',
  week_end: '2026-12-20',
  meeting_count: meetings.length,
  decision_count: decisions.length,
  pending_analysis_count: 0,
  upcoming_count: 0,
  topic_count: 0,
  is_quiet: false,
  is_live: false,
  published_at: '2026-12-21T00:00:00Z',
  previous_week_start: null,
  next_week_start: null,
  last_meeting_week_start: null,
  sections: { decisions, meetings, topics: [], next_week: [], analysed_since: [] },
})

const picturesIn = (html: string) => [...html.matchAll(/data-story-picture="([^"]+)"/g)].map((m) => m[1]!)

describe('dedup stories and pictures (#5346)', () => {
  it('distinctStoryPictures keeps the first picture and replaces duplicates with distinct neighbors', () => {
    const fn = (storyPictures as Record<string, unknown>).distinctStoryPictures as
      | ((primaries: storyPictures.StoryPictureName[]) => storyPictures.StoryPictureName[])
      | undefined
    expect(typeof fn).toBe('function')
    const out = fn!(['public-meeting', 'public-meeting', 'public-meeting'])
    expect(out[0]).toBe('public-meeting')
    expect(new Set(out).size).toBe(3)
    const police = fn!(['public-safety', 'public-safety', 'public-safety', 'public-safety'])
    expect(police[0]).toBe('public-safety')
    expect(new Set(police).size).toBe(4)
  })

  it('topStories deduplicates repeated stories with the same normalized title', () => {
    const ed = makeEdition([
      line('d1', 'Alcohol License Fee  Increase', 1, { source_url: 'https://www.youtube.com/watch?v=aaaaaaaaaaa' }),
      line('d2', 'alcohol license fee increase', 2, { source_url: 'https://www.youtube.com/watch?v=bbbbbbbbbbb' }),
      line('d3', 'Bridge Repair Contract', 3, { source_url: 'https://www.youtube.com/watch?v=ccccccccccc' }),
    ])
    const titles = townFront.topStories(ed, 3).map((l) => l.source_id)
    expect(titles).toEqual(['d1', 'd3'])
  })

  it('excludeNewsStories removes the lead news story so it is not repeated in two sections', () => {
    const fn = (townFront as Record<string, unknown>).excludeNewsStories as
      | ((data: NewsResponse | undefined, ids: Iterable<string>) => NewsResponse | undefined)
      | undefined
    expect(typeof fn).toBe('function')
    const data: NewsResponse = {
      total: 2,
      checked_through: null,
      items: [
        {
          news_story_id: 'n1',
          news_item_id: 'ni1',
          title: 'City Council approves Flock camera rules',
          title_marked: 'City Council approves Flock camera rules',
          state_code: 'GA',
          publisher: 'AJC',
          author: null,
          story_at: '2026-12-20T00:00:00Z',
          url: 'https://example.org/n1',
        },
        {
          news_story_id: 'n2',
          news_item_id: 'ni2',
          title: 'Atlanta opens new warming center',
          title_marked: 'Atlanta opens new warming center',
          state_code: 'GA',
          publisher: 'AJC',
          author: null,
          story_at: '2026-12-19T00:00:00Z',
          url: 'https://example.org/n2',
        },
      ],
    }
    const filtered = fn!(data, ['n1'])
    expect(filtered?.items.map((i) => i.news_story_id)).toEqual(['n2'])
  })

  it('ComingUp renders 3 distinct pictures for 3 generic meeting titles', () => {
    const items: townFront.ComingUpItem[] = [
      { key: 'u1', title: 'Committee Meeting', href: null, hrefLabel: 'View the agenda', date: '2026-12-28', details: ['10:00 AM'], canceled: false },
      { key: 'u2', title: 'Regular Session', href: null, hrefLabel: 'View the agenda', date: '2026-12-29', details: ['1:00 PM'], canceled: false },
      { key: 'u3', title: 'Special Meeting', href: null, hrefLabel: 'View the agenda', date: '2026-12-30', details: ['3:00 PM'], canceled: false },
    ]
    const pics = picturesIn(draw(<ComingUp items={items} today="2026-12-25" place={{ name: 'Atlanta' }} />))
    expect(pics).toHaveLength(3)
    expect(pics[0]).toBe('public-meeting')
    expect(new Set(pics).size).toBe(3)
  })

  it('PublicSafetyNewsSection renders distinct pictures when all stories share one topic slug', () => {
    const mk = (id: string, title: string): PublicSafetyNewsItem => ({
      news_item_id: id,
      topic_slug: 'police-staffing',
      title,
      url: `https://example.org/${id}`,
      publisher: 'Local Paper',
      story_at: '2026-12-20T00:00:00Z',
    } as PublicSafetyNewsItem)
    const html = draw(
      <PublicSafetyNewsSection
        items={[mk('p1', 'Police hiring plan'), mk('p2', 'Patrol schedule update'), mk('p3', 'Officer retention report'), mk('p4', 'New academy class')]}
        place={{ jurisdiction_id: 'atlanta_1304000' }}
      />,
    )
    const pics = picturesIn(html)
    expect(pics).toHaveLength(4)
    expect(pics[0]).toBe('public-safety')
    expect(new Set(pics).size).toBe(4)
  })
})

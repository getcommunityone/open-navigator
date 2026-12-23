import { describe, expect, it } from 'vitest'
import { askedStory, homeDataCenterQueriesActive, scrollToStoryForTopic, showsOtherStory, showsTopicRow, tabKeyTarget, withStory } from './homeTopic'

describe('home topic param (#1350)', () => {
  it('reads topic, then the legacy story, else empty', () => {
    expect(askedStory(new URLSearchParams('topic=guns'))).toBe('guns')
    expect(askedStory(new URLSearchParams('story=pickleball'))).toBe('pickleball')
    expect(askedStory(new URLSearchParams('topic=guns&story=pickleball'))).toBe('guns')
    expect(askedStory(new URLSearchParams('state=AL'))).toBe('')
  })
  it('sets topic, keeps the place, drops the legacy story and the default', () => {
    expect(withStory(new URLSearchParams('state=AL&city=Tuscaloosa&story=x'), 'guns').toString()).toBe('state=AL&city=Tuscaloosa&topic=guns')
    expect(withStory(new URLSearchParams('state=AL&topic=guns'), 'data-centers').toString()).toBe('state=AL')
  })
  it('moves between tabs and wraps', () => {
    expect(tabKeyTarget('ArrowRight', 2, 3)).toBe(0)
    expect(tabKeyTarget('ArrowLeft', 0, 3)).toBe(2)
    expect(tabKeyTarget('Home', 2, 3)).toBe(0)
    expect(tabKeyTarget('End', 0, 3)).toBe(2)
    expect(tabKeyTarget('a', 0, 3)).toBeNull()
  })
})

describe('showsOtherStory (#2439)', () => {
  it('reads no ?topic= and data-centers as the default story', () => {
    expect(showsOtherStory('')).toBe(false)
    expect(showsOtherStory('data-centers')).toBe(false)
  })
  it('reads another slug as another story', () => {
    expect(showsOtherStory('traffic-safety')).toBe(true)
  })
})

describe('homeDataCenterQueriesActive (#3479)', () => {
  it('fetches data-centers paths only while that card is shown', () => {
    expect(homeDataCenterQueriesActive('')).toBe(true)
    expect(homeDataCenterQueriesActive('data-centers')).toBe(true)
    expect(homeDataCenterQueriesActive('traffic-safety')).toBe(false)
    expect(homeDataCenterQueriesActive('jobs-and-workforce')).toBe(false)
  })
})

describe('topic pill scrolls to the map (#2687, #4138)', () => {
  it('brings the story map into view, smooth unless the reader wants less motion', () => {
    const calls: unknown[] = []
    const doc = { getElementById: (id: string) => ({ scrollIntoView: (o: unknown) => calls.push([id, o]) }) as unknown as HTMLElement }
    scrollToStoryForTopic(doc, false)
    scrollToStoryForTopic(doc, true)
    expect(calls).toEqual([
      ['data-stories', { behavior: 'smooth', block: 'start' }],
      ['data-stories', { behavior: 'auto', block: 'start' }],
    ])
  })
  it('draws the topic row on topic drill-down pages only, never on home (/) or the /stories hub (#5143)', () => {
    for (const p of ['/stories/guns/alabama', '/stories/data-centers', '/challenge/guns', '/browse-topics']) expect(showsTopicRow(p)).toBe(true)
    for (const p of ['/', '/stories', '/stories/', '/search', '/your-town', '/jurisdiction/0177256', '/about', '/stories-old']) expect(showsTopicRow(p)).toBe(false)
  })
})

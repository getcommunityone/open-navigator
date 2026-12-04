import { describe, expect, it } from 'vitest'
import { isStoryPage } from './storyPage'

describe('isStoryPage: the pages where the story has its own bar for the place and the topic (#1764)', () => {
  it('is a story when the address names one', () => {
    expect(isStoryPage('/stories/data-centers')).toBe(true)
    expect(isStoryPage('/stories/water-fluoridation')).toBe(true)
    expect(isStoryPage('/stories/guns/')).toBe(true)
  })

  it('is not the list of stories, the home page or any other page', () => {
    expect(isStoryPage('/stories')).toBe(false)
    expect(isStoryPage('/stories/')).toBe(false)
    expect(isStoryPage('/')).toBe(false)
    expect(isStoryPage('/search')).toBe(false)
    expect(isStoryPage('/storiesque/data-centers')).toBe(false)
  })
})

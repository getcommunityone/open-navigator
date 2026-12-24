import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// #5189: Home keeps the header as the single place switcher (no inline PlaceControl dropdown in the Home headline)
// and shows the same headline with its real meeting count on both desktop and phone (AGENTS.md #5103).
describe('Home single place switcher and matching desktop/phone headline (#5189)', () => {
  const homeDataStories = readFileSync(new URL('./HomeDataStories.tsx', import.meta.url), 'utf8')
  const homeTopicStoryCard = readFileSync(new URL('./HomeTopicStoryCard.tsx', import.meta.url), 'utf8')
  const homeCandidateTopicCard = readFileSync(new URL('./HomeCandidateTopicCard.tsx', import.meta.url), 'utf8')

  it('does not pass onPlaceApply to HomeStoryTitle or HomeStorySubhead on Home cards', () => {
    expect(homeDataStories).not.toMatch(/<HomeStoryTitle[\s\S]*?onPlaceApply=/)
    expect(homeDataStories).not.toMatch(/<HomeStorySubhead[\s\S]*?onPlaceApply=/)
    expect(homeTopicStoryCard).not.toMatch(/<HomeStoryTitle[\s\S]*?onPlaceApply=/)
    expect(homeTopicStoryCard).not.toMatch(/<HomeStorySubhead[\s\S]*?onPlaceApply=/)
    expect(homeCandidateTopicCard).not.toContain('<PlaceControl')
  })

  it('does not strip the meeting count from desktop headlines in HomeDataStories', () => {
    expect(homeDataStories).not.toContain('withoutHeadlineCount')
  })
})

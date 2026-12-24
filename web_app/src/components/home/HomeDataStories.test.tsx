import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

// Target sitemap item C (#5104): Home keeps a compact headline with an inline town finder, the place in the headline
// ("[America ▾] has 9,590 meetings…", #1206). #5189: the headline gives its real meeting count on desktop and phone alike
// (AGENTS.md #5103).
describe('Home headline: inline town finder and matching desktop/phone count (#5104 item C, #5189)', () => {
  const homeDataStories = readFileSync(new URL('./HomeDataStories.tsx', import.meta.url), 'utf8')
  const homeTopicStoryCard = readFileSync(new URL('./HomeTopicStoryCard.tsx', import.meta.url), 'utf8')
  const homeCandidateTopicCard = readFileSync(new URL('./HomeCandidateTopicCard.tsx', import.meta.url), 'utf8')

  it('keeps the place in the Home headline as its inline place control (item C)', () => {
    expect(homeDataStories).toMatch(/<HomeStoryTitle[^>]*?onPlaceApply=\{applyPlace\}/)
    expect(homeTopicStoryCard).toMatch(/<HomeStoryTitle[^>]*?onPlaceApply=\{onPlaceApply\}/)
    expect(homeCandidateTopicCard).toContain('<PlaceControl')
  })

  it('does not strip the meeting count from desktop headlines in HomeDataStories', () => {
    expect(homeDataStories).not.toContain('withoutHeadlineCount')
  })
})

import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { captionText, heroCaption, heroTitleStyle, pickCaption } from './storyCaption'
import type { StoryScope } from './dataStory'

const national = { stateCode: null, stateName: null, city: null } as unknown as StoryScope

describe('hero title at once (#2604)', () => {
  const picked = pickCaption('traffic-safety', null, national)
  it('is neutral and not hidden while the facts are pending', () => {
    const c = heroCaption(true, picked, national)
    expect(captionText(c, 'traffic safety')).toBe('What America said about traffic safety')
    expect(c.basis).toBeNull()
    expect(heroTitleStyle(true)).not.toHaveProperty('visibility')
    expect(heroTitleStyle(true)?.minHeight).toBeTruthy()
  })
  it('is the data title once the facts are loaded', () => {
    expect(heroCaption(false, picked, national)).toBe(picked)
    expect(heroTitleStyle(false)).toBeUndefined()
  })
})

describe('the title has one size (#3763, owner: it "starts big and ugly and then snaps to a smaller" size)', () => {
  const read = (f: string) => readFileSync(join(__dirname, '..', f), 'utf8')
  it('has the same class whatever the words, so nothing changes when the facts arrive', () => {
    for (const f of ['components/home/HomeTopicStoryCard.tsx', 'components/home/HomeDataStories.tsx', 'components/home/HomeCandidateTopicCard.tsx']) {
      const classes = [...read(f).matchAll(/className=("[^"]*?home-story-headline[^"]*"|`[^`]*?home-story-headline[^`]*`|\{[^}]*?home-story-headline[^}]*\})/g)].map((m) => m[1])
      expect(classes, f).toEqual(['"font-display home-story-headline"'])
    }
  })
  it('no size rule depends on how long the title is', () => {
    expect(read('pages/HomeV9.tsx')).not.toMatch(/home-story-headline\.[\w-]+/)
  })
})

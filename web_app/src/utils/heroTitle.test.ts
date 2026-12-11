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

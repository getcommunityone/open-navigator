// #2240: the place control's caret follows a possessive ("America’s ▾ meetings …"), never splits it.
import { describe, expect, it } from 'vitest'
import { foldPlacePossessive, placeWithPossessive } from './captionPlace'
import type { StoryTitlePart } from './dataStory'

const P = { blank: 'place' } as const

describe('foldPlacePossessive', () => {
  it('moves a leading ’s after the place blank into the place control', () => {
    const t: StoryTitlePart[] = [P, '’s meetings mostly opposed adding shelter and services.']
    const { template, possessive } = foldPlacePossessive(t)
    expect(possessive).toBe(true)
    expect(template).toEqual([P, ' meetings mostly opposed adding shelter and services.'])
    expect(placeWithPossessive('America', possessive)).toBe('America’s')
    expect(t[1]).toBe('’s meetings mostly opposed adding shelter and services.') // input untouched
  })

  it('leaves a title without a possessive as it is', () => {
    const t: StoryTitlePart[] = [P, ' is divided on ', { blank: 'topic' }, '.']
    const { template, possessive } = foldPlacePossessive(t)
    expect(possessive).toBe(false)
    expect(template).toBe(t)
    expect(placeWithPossessive('America', possessive)).toBe('America')
  })
})

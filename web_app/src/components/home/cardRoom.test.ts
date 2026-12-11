import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { CARD_ROOM_MIN, cardRoom } from './HomeTopicStoryCard'

describe('the hover card room (#3179)', () => {
  it('is the space under the slot to the bottom of the screen, less a small gap', () => {
    expect(cardRoom(800, 446)).toBe(800 - 446 - 16)
  })
  it('never drops below the least room, so the video and its details still show', () => {
    expect(cardRoom(600, 520)).toBe(CARD_ROOM_MIN)
    expect(cardRoom(400, 900)).toBe(CARD_ROOM_MIN)
  })
})

describe('the home page style sheet (#3179)', () => {
  // A stray brace in the template swallowed the next @media block (the phone layout) in review.
  it('has balanced braces, so no block swallows the next one', () => {
    const src = readFileSync(resolve(__dirname, '../../pages/HomeV9.tsx'), 'utf8')
    const css = src.slice(src.indexOf('const FONTS = `') + 'const FONTS = `'.length)
    const sheet = css.slice(0, css.indexOf('`'))
    let depth = 0
    for (const ch of sheet) {
      if (ch === '{') depth += 1
      if (ch === '}') depth -= 1
      expect(depth).toBeGreaterThanOrEqual(0)
    }
    expect(depth).toBe(0)
  })
})

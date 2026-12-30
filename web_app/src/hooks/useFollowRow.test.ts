import { describe, expect, it } from 'vitest'
import { rowScrollTop } from './useFollowRow'

describe('rowScrollTop: the list follows the line being spoken (#5678)', () => {
  it('leaves the list alone while the line shows in full', () => {
    expect(rowScrollTop(0, 300, 0, 40)).toBeNull()
    expect(rowScrollTop(100, 300, 360, 40)).toBeNull()
  })

  it('brings a line below, above or half cut off a third of the way down the list', () => {
    expect(rowScrollTop(0, 300, 900, 40)).toBe(800)
    expect(rowScrollTop(800, 300, 400, 40)).toBe(300)
    expect(rowScrollTop(0, 300, 280, 40)).toBe(180)
  })

  it('never asks for a place above the first line', () => {
    expect(rowScrollTop(200, 300, 10, 40)).toBe(0)
  })
})

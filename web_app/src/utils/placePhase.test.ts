import { describe, expect, it } from 'vitest'
import { placeLoadingText, placePhase } from './placePhase'

describe('placePhase: pending, has records, none (#1708)', () => {
  it('is pending while the place is still settling, whatever the counts say', () => {
    expect(placePhase({ settling: true, meetings: 'ready', counts: [1859] })).toBe('pending')
    expect(placePhase({ settling: true, meetings: 'loading', counts: [] })).toBe('pending')
  })
  it('is pending while the meeting counts load, never "none"', () => {
    expect(placePhase({ settling: false, meetings: 'loading', counts: [] })).toBe('pending')
    expect(placePhase({ settling: false, meetings: 'loading', counts: [0, null, undefined] })).toBe('pending')
  })
  it('has records when any count is above 0', () => {
    expect(placePhase({ settling: false, meetings: 'ready', counts: [71, 0] })).toBe('records')
    expect(placePhase({ settling: false, meetings: 'ready', counts: [0, 3] })).toBe('records')
  })
  it('is none only once loaded with nothing on record', () => {
    expect(placePhase({ settling: false, meetings: 'ready', counts: [0, null, undefined] })).toBe('none')
    expect(placePhase({ settling: false, meetings: 'ready', counts: [] })).toBe('none')
  })
})

describe('placeLoadingText', () => {
  it('names the place and states no figure', () => {
    const t = placeLoadingText('Texas')
    expect(t.headline).toBe('Loading Texas…')
    expect(t.empty).toBe(false)
    expect(t.failed).toBe(false)
    expect(`${t.headline} ${t.context}`).not.toMatch(/\d/)
    expect(`${t.headline} ${t.context}`).not.toMatch(/no meeting records/i)
  })
})

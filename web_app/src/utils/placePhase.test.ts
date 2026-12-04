import { describe, expect, it } from 'vitest'
import { placeLoadingText, placePhase } from './placePhase'

describe('placePhase: pending, failed, loaded (#1708)', () => {
  it('is pending while the place is still settling, whatever else is known', () => {
    expect(placePhase({ settling: true, meetings: 'ready' })).toBe('pending')
    expect(placePhase({ settling: true, meetings: 'loading' })).toBe('pending')
    expect(placePhase({ settling: true, meetings: 'error' })).toBe('pending')
  })
  it('is pending while the meeting counts load', () => {
    expect(placePhase({ settling: false, meetings: 'loading' })).toBe('pending')
    expect(placePhase({ settling: false, meetings: undefined })).toBe('pending')
  })
  it('is failed when the meeting counts could not be loaded: never "loaded", so never "no records"', () => {
    expect(placePhase({ settling: false, meetings: 'error' })).toBe('failed')
  })
  it('is loaded once the meeting counts are in; only then may a place be said to have none', () => {
    expect(placePhase({ settling: false, meetings: 'ready' })).toBe('loaded')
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

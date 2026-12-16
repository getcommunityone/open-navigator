import { describe, expect, it } from 'vitest'
import { LAUNCH_GATE_TEXT, launchGate } from './launchStatusGate'

describe('launch status gate (#3695)', () => {
  it('says it is checking before the first answer', () => {
    expect(launchGate({ hasData: false, isError: false })).toBe('checking')
    expect(LAUNCH_GATE_TEXT.checking).toMatch(/Checking/)
  })

  it('says the check failed when no answer ever came', () => {
    expect(launchGate({ hasData: false, isError: true })).toBe('failed')
    expect(LAUNCH_GATE_TEXT.failed).toMatch(/Couldn't check/)
  })

  it('keeps the buttons after a good poll, even if a later poll fails', () => {
    expect(launchGate({ hasData: true, isError: true })).toBe('ready')
    expect(launchGate({ hasData: true, isError: false })).toBe('ready')
  })
})

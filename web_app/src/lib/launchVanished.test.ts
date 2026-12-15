import { describe, expect, it } from 'vitest'
import { LAUNCH_VANISHED_STOP, vanishedLaunchSteps } from './launchVanished'

describe('vanished launch steps (#3414)', () => {
  it('keeps a dead launch with no exit status and leaves a live one out', () => {
    const rows = vanishedLaunchSteps([
      {
        step: 'discover',
        state: 'vanished',
        ended_reason: 'process ended without an exit status',
        last_line: 'Missing counties mappings in CA: 6',
        last_at: '2026-12-12T13:52:23+00:00',
      },
      { step: 'catalog', state: 'running' },
      { step: 'captions', state: 'exited', ended_reason: 'finished' },
    ])
    expect(rows.map((r) => r.step)).toEqual(['discover'])
    expect(LAUNCH_VANISHED_STOP).toBe(
      'Stopped: the process ended without an exit status',
    )
  })

  it('is empty when nothing has vanished', () => {
    expect(vanishedLaunchSteps(undefined)).toEqual([])
    expect(vanishedLaunchSteps([{ step: 'discover', state: 'running' }])).toEqual([])
  })
})

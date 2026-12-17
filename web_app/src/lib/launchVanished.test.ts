import { describe, expect, it } from 'vitest'
import {
  LAUNCH_VANISHED_STOP,
  outsideRunningSteps,
  pageJobsBusy,
  plainLogLine,
  vanishedLaunchSteps,
} from './launchVanished'

describe('a job started outside the page (#3902)', () => {
  it('lists a running step the page did not start, and not its own', () => {
    const steps = [
      { step: 'discover', state: 'running' },
      { step: 'catalog', state: 'running' },
      { step: 'captions', state: 'exited' },
    ]
    expect(outsideRunningSteps(steps, ['catalog']).map((s) => s.step)).toEqual(['discover'])
    expect(outsideRunningSteps(undefined, [])).toEqual([])
  })

  it('leaves the other Run buttons on while a job started elsewhere runs', () => {
    expect(pageJobsBusy(0, true, 1)).toBe(false)
    expect(pageJobsBusy(1, true, 1)).toBe(true)
    expect(pageJobsBusy(0, true, 0)).toBe(true)
    expect(pageJobsBusy(0, false, 0)).toBe(false)
  })

  it('drops the time, level and module from a log line', () => {
    expect(
      plainLogLine(
        '2026-12-15 20:12:19.303 | SUCCESS  | __main__:main:233 - Done — wrote 5 new/updated event row(s)',
      ),
    ).toBe('Done — wrote 5 new/updated event row(s)')
    expect(plainLogLine('Missing counties mappings in CA: 6')).toBe('Missing counties mappings in CA: 6')
    expect(plainLogLine(undefined)).toBe('')
  })
})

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
    ], Date.parse('2026-12-12T15:00:00Z'))
    expect(rows.map((r) => r.step)).toEqual(['discover'])
    expect(LAUNCH_VANISHED_STOP).toBe(
      'Stopped: the process ended without an exit status',
    )
  })

  it('drops a run that ended more than 3 days ago (#4346)', () => {
    const now = Date.parse('2026-12-17T16:40:00Z')
    const rows = vanishedLaunchSteps(
      [
        { step: 'analyze', state: 'vanished', last_at: '2026-12-04T12:19:10+00:00' },
        { step: 'catalog', state: 'vanished', last_at: '2026-12-16T12:00:00+00:00' },
        { step: 'all', state: 'vanished' },
      ],
      now,
    )
    expect(rows.map((r) => r.step)).toEqual(['catalog', 'all'])
  })

  it('is empty when nothing has vanished', () => {
    expect(vanishedLaunchSteps(undefined)).toEqual([])
    expect(vanishedLaunchSteps([{ step: 'discover', state: 'running' }])).toEqual([])
  })
})

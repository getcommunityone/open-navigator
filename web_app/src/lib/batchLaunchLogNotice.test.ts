import { describe, expect, it } from 'vitest'
import { describeRunEnd, formatRunStart, launchLogNotice } from './batchLaunchLogNotice'

// Local times, so the test reads the same in any time zone.
const now = new Date(2026, 11, 15, 21, 5)
const started = new Date(2026, 11, 15, 8, 3, 55).toISOString()
const path = 'data/cache/batch_jobs/launch_catalog_20261215_080355.log'

describe('launchLogNotice (#3967)', () => {
  it('says an ended failed run is not running, with when it started and how it ended', () => {
    const n = launchLogNotice({ path, is_live: false, started_at: started, exit_code: 127, ended_reason: 'exit 127' }, { now })
    expect(n).toEqual({ kind: 'ended', text: 'Not running. Last run: today 8:03 am, failed (exit 127).' })
  })

  it('says an ended good run finished', () => {
    const n = launchLogNotice({ path, is_live: false, started_at: started, exit_code: 0, ended_reason: 'finished' }, { now })
    expect(n?.text).toBe('Not running. Last run: today 8:03 am, finished.')
  })

  it('shows nothing above a live run', () => {
    expect(launchLogNotice({ path, is_live: true, started_at: started }, { now, lastFileAt: now.toISOString() })).toBeNull()
  })

  it('says a job started elsewhere is running when files land but the log run has ended', () => {
    const twoMinAgo = new Date(now.getTime() - 2 * 60 * 1000).toISOString()
    const n = launchLogNotice(
      { path, is_live: false, started_at: started, exit_code: 127, ended_reason: 'exit 127' },
      { now, lastFileAt: twoMinAgo },
    )
    expect(n?.kind).toBe('elsewhere')
    expect(n?.text).toBe(
      'A job started elsewhere is running this step. The log below is from an earlier run: today 8:03 am, failed (exit 127).',
    )
  })

  it('treats old files as nothing running', () => {
    const hourAgo = new Date(now.getTime() - 60 * 60 * 1000).toISOString()
    const n = launchLogNotice({ path, is_live: false, started_at: started, exit_code: 0 }, { now, lastFileAt: hourAgo })
    expect(n?.kind).toBe('ended')
  })

  it('shows nothing with no log, or from an API that predates is_live', () => {
    expect(launchLogNotice(null, { now })).toBeNull()
    expect(launchLogNotice({ path: '' , is_live: false }, { now })).toBeNull()
    expect(launchLogNotice({ path }, { now })).toBeNull()
  })
})

describe('describeRunEnd / formatRunStart', () => {
  it('names a run that left no exit status', () => {
    expect(describeRunEnd({ exit_code: null, ended_reason: 'process ended without an exit status' })).toBe(
      'ended without an exit status',
    )
    expect(describeRunEnd({ exit_code: null, ended_reason: 'stopped by the owner' })).toBe('stopped by the owner')
  })
  it('says yesterday and older dates plainly', () => {
    expect(formatRunStart(new Date(2026, 11, 14, 17, 16).toISOString(), now)).toBe('yesterday 5:16 pm')
    expect(formatRunStart(new Date(2026, 11, 12, 8, 3).toISOString(), now)).toBe('Dec 12, 8:03 am')
    expect(formatRunStart('not a date', now)).toBeNull()
  })
})

import { describe, expect, it } from 'vitest'
import { batchRowsStale } from './pipelineHeader'

describe('when the page may call a job stalled (#4346)', () => {
  const quiet = { runningRows: 1, liveSteps: 0, fromSaved: false, secondsSinceActivity: 7200 }

  it('needs an hour without progress in numbers counted now', () => {
    expect(batchRowsStale(quiet)).toBe(true)
    expect(batchRowsStale({ ...quiet, secondsSinceActivity: 600 })).toBe(false)
    expect(batchRowsStale({ ...quiet, secondsSinceActivity: null })).toBe(false)
    expect(batchRowsStale({ ...quiet, runningRows: 0 })).toBe(false)
  })

  it('never says so from saved numbers', () => {
    expect(batchRowsStale({ ...quiet, fromSaved: true, secondsSinceActivity: 46_800 })).toBe(false)
  })

  it('never says so while a job is running, also one started outside the page', () => {
    expect(batchRowsStale({ ...quiet, liveSteps: 1 })).toBe(false)
  })
})

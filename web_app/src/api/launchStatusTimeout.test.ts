import { describe, expect, it } from 'vitest'
import { LAUNCH_STATUS_TIMEOUT_MS } from './batchJobs'

describe('launch status timeout (#4514)', () => {
  it('waits long enough for a busy machine to answer', () => {
    // Measured 20 to 40 s at load 33 to 44 after a restart; a 10 s cut-off kept the page on "Checking…".
    expect(LAUNCH_STATUS_TIMEOUT_MS).toBeGreaterThanOrEqual(45_000)
  })
})

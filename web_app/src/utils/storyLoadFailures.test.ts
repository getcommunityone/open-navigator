import { describe, expect, it } from 'vitest'
import { failedParts, failureNoticeText, showFailureNotice } from './storyLoadFailures'
import type { StoryStatus } from './dataStory'

describe('story load failures (#1694)', () => {
  it('lists only the parts whose request failed', () => {
    const status = { 'job-claims': 'error', sites: 'ready', concerns: 'loading', decisions: 'error' } as StoryStatus
    expect(failedParts(status)).toEqual(['job-claims', 'decisions'])
  })

  it('shows the one notice only for two or more failures', () => {
    expect(showFailureNotice([])).toBe(false)
    expect(showFailureNotice(['a'])).toBe(false)
    expect(showFailureNotice(['a', 'b'])).toBe(true)
    expect(failureNoticeText(['a'])).toBeNull()
    expect(failureNoticeText(['a', 'b', 'c'])).toBe('3 parts of this story could not be loaded right now.')
  })
})

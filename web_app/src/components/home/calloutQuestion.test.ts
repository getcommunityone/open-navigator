import { describe, expect, it } from 'vitest'
import { calloutQuestion } from './calloutQuestion'

describe('calloutQuestion (#2592)', () => {
  it('names the chosen question', () => {
    expect(calloutQuestion({ question: 'approve the named data center project', proposition: 'data-centers.p1-approve-project' })).toBe(
      'Question: Approve the named data center project',
    )
  })
  it('says nothing under All questions or without a question', () => {
    expect(calloutQuestion({ question: null, proposition: 'all' })).toBeNull()
    expect(calloutQuestion({ question: 'approve it', proposition: 'all' })).toBeNull()
    expect(calloutQuestion(null)).toBeNull()
  })
})

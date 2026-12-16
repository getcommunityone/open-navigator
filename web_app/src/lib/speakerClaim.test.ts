import { describe, expect, it } from 'vitest'
import {
  EMPTY_SPEAKER_CLAIM_FORM as E,
  speakerClaimBody,
  speakerClaimError,
  speakerClaimProblem,
  type SpeakerClaimForm,
} from './speakerClaim'

const f = (patch: Partial<SpeakerClaimForm>): SpeakerClaimForm => ({ ...E, ...patch })

describe('speaker claim form rules (#1064), as the API checks them', () => {
  it('a claim needs the meeting confirmed, the gist and a name', () => {
    expect(speakerClaimProblem(f({ action: 'claim' }))).toBe('Confirm that you spoke at this meeting.')
    expect(speakerClaimProblem(f({ action: 'claim', confirmsMeeting: true, gist: '   ' }))).toMatch(/gist/)
    expect(speakerClaimProblem(f({ action: 'claim', confirmsMeeting: true, gist: 'zoning' }))).toMatch(/full name/)
    expect(speakerClaimProblem(f({ action: 'claim', confirmsMeeting: true, gist: 'zoning', displayName: 'Pat Q.' }))).toBeNull()
  })

  it('a correction needs a name or a note', () => {
    const base = f({ action: 'correct', confirmsMeeting: true, gist: 'zoning' })
    expect(speakerClaimProblem(base)).toMatch(/right name/)
    expect(speakerClaimProblem({ ...base, note: 'not me' })).toBeNull()
  })

  it('hide and remove need no proof; feedback needs a note', () => {
    expect(speakerClaimProblem(f({ action: 'hide' }))).toBeNull()
    expect(speakerClaimProblem(f({ action: 'remove' }))).toBeNull()
    expect(speakerClaimProblem(f({ action: 'feedback' }))).toBe('Write your feedback.')
    expect(speakerClaimProblem(f({ action: 'feedback', note: 'thanks' }))).toBeNull()
  })

  it('refuses text over the API limits', () => {
    expect(speakerClaimProblem(f({ action: 'feedback', note: 'x'.repeat(4001) }))).toMatch(/4000/)
  })

  it('the body trims whitespace and never sends a name with hide or remove', () => {
    expect(speakerClaimBody(f({ action: 'claim', confirmsMeeting: true, gist: '  the  road ', displayName: ' Pat  Q. ' }))).toEqual({
      requested_action: 'claim', confirms_meeting: true, gist: 'the road', display_name: 'Pat Q.', note: null,
    })
    expect(speakerClaimBody(f({ action: 'hide', confirmsMeeting: true, gist: 'x', displayName: 'Pat' }))).toEqual({
      requested_action: 'hide', confirms_meeting: false, gist: null, display_name: null, note: null,
    })
  })

  it('says plainly why a request failed', () => {
    expect(speakerClaimError({ response: { status: 401 } })).toMatch(/sign in/i)
    expect(speakerClaimError({ response: { status: 404 } })).toMatch(/couldn't find/)
    expect(speakerClaimError({ response: { status: 429, data: { detail: 'You have many open requests' } } })).toBe('You have many open requests')
    expect(speakerClaimError(new Error('network'))).toMatch(/try again later/)
  })
})

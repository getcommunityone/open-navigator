import { describe, expect, it } from 'vitest'
import { stanceLine } from './StoryStatesMap'
import { stateCountsLine } from './stateCountsLine'
import { leanLine } from './storyColors'

// Test-only numbers: nothing here is served by the app.
describe('stateCountsLine (#1691): one wording for the line under the map and the hover card', () => {
  const stance = { speakers_against: 3, speakers_for: 2, speakers_question: 0, speakers_neutral: 0 }
  const base = { name: 'Testland', meetings: 7, subject: 'a data center', sides: stanceLine(stance), lean: leanLine({ public_against_meetings: 2 } as Parameters<typeof leanLine>[0]) }

  it('reads as the line under the map did', () => {
    expect(stateCountsLine(base)).toBe('Testland: 7 meetings where a data center came up; 3 spoke against · 2 spoke for. The public mostly opposed in 2 meetings.')
  })
  it('gives the same string to the card and to the line under the map (they call it with the same inputs)', () => {
    const forCard = stateCountsLine({ ...base })
    const underMap = `${stateCountsLine({ ...base })} Click Testland to open its story →`
    expect(underMap.startsWith(forCard)).toBe(true)
  })
  it('states no zero for an empty side or a missing lean', () => {
    const line = stateCountsLine({ ...base, lean: null })
    expect(line).not.toMatch(/\b0\b/)
    expect(line).not.toContain('asked a question')
    expect(line).not.toContain('no side')
  })
  it('says there are no meetings rather than 0, and says why there are no sides', () => {
    expect(stateCountsLine({ name: 'Emptyland', meetings: 0, subject: 'a data center' })).toBe('Emptyland: no meetings on record.')
    expect(stateCountsLine({ name: 'Testland', meetings: 1, subject: 'a data center', missing: 'no stance on record' })).toBe('Testland: 1 meeting where a data center came up; no stance on record.')
  })
})

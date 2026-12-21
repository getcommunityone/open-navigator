import { describe, expect, it } from 'vitest'
import { stanceLine } from './StoryStatesMap'
import { cardCountsLine, stateCountsLine } from './stateCountsLine'
import { leanLine } from './storyColors'

// Test-only numbers: nothing here is served by the app.
describe('stateCountsLine (#1691): one wording for the line under the map and the hover card', () => {
  const stance = { speakers_against: 3, speakers_for: 2, speakers_question: 0, speakers_neutral: 0 }
  const base = { name: 'Testland', meetings: 7, subject: 'a data center', sides: stanceLine(stance), lean: leanLine({ public_against_meetings: 2 } as Parameters<typeof leanLine>[0]) }

  it('reads as the line under the map did', () => {
    expect(stateCountsLine(base)).toBe('Testland: 7 meetings whose records mention data centers; 3 spoke against · 2 spoke for. The public mostly opposed in 2 meetings.')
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
    expect(stateCountsLine({ name: 'Emptyland', meetings: 0, subject: 'a data center' })).toBe('Emptyland: no meetings found.')
    expect(stateCountsLine({ name: 'Testland', meetings: 1, subject: 'a data center', missing: 'no side known' })).toBe('Testland: 1 meeting whose records mention data centers; no side known.')
  })
  // Two different measures: speakers counted by hand, and a reading of the meeting. "no side known. The public
  // mostly opposed in 1 meeting." reads as a contradiction, and the card now opens with it.
  it('does not say there is no side known when the meeting reading gives one', () => {
    const lean = leanLine({ public_against_meetings: 1 } as Parameters<typeof leanLine>[0])
    const line = stateCountsLine({ name: 'Testland', meetings: 3, subject: 'a data center', missing: 'no side known', lean })
    expect(line).not.toContain('no side known')
    expect(line).toBe(`Testland: 3 meetings whose records mention data centers. ${lean}`)
  })
  it('joins a sides line that starts a sentence without a capital after the semicolon', () => {
    const line = stateCountsLine({ name: 'Testland', meetings: 3, subject: 'gun control', sides: 'In 3 meetings where the public spoke: 2 against · 1 for' })
    expect(line).toBe('Testland: 3 meetings where gun control came up; in 3 meetings where the public spoke: 2 against · 1 for.')
  })
})

describe('cardCountsLine (#1691, #2450): the one small line a hover card opens with', () => {
  it('is the place and its meeting count only, never the full sentence', () => {
    const o = { name: 'Testland', meetings: 524, subject: 'a data center', sides: '3 spoke against' }
    expect(cardCountsLine(o)).toBe('Testland · 524 meetings')
    expect(cardCountsLine({ ...o, meetings: 1 })).toBe('Testland · 1 meeting')
    expect(cardCountsLine(o)).not.toBe(stateCountsLine(o))
  })
  it('is nothing when no meeting is counted: a card with a quote never opens with "no meetings found"', () => {
    expect(cardCountsLine({ name: 'Testland', meetings: 0, subject: 'a data center' })).toBeNull()
  })
})

describe('no "AI reading" sentence text on the box map (#1236)', () => {
  it('stanceLine and leanLine never say "AI reading"', () => {
    const s = { speakers_against: 3, speakers_for: 1, speakers_question: 0, speakers_neutral: 0 }
    expect(stanceLine(s, 'meetings')).not.toMatch(/AI read/i)
    expect(stanceLine(s)).not.toMatch(/AI read/i)
    expect(leanLine({ public_against_meetings: 3, disagreement_meetings: 1 } as Parameters<typeof leanLine>[0])).not.toMatch(/AI read/i)
  })
})

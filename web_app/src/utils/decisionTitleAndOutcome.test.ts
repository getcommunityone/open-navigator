import { describe, expect, it } from 'vitest'
import { isProcedural, outcomeLabel, outcomeTone } from './decisionOutcome'
import { plainDecisionTitle } from './plainDecisionTitle'

describe('decision outcomes (#5093)', () => {
  it('groups what the record says', () => {
    for (const o of ['Approved', 'Adopted', 'Approved on substitute', 'Passed']) expect(outcomeTone(o)).toBe('approved')
    for (const o of ['Held', 'Held Over', 'Deferred', 'Tabled', 'Postponed', 'Continued', 'Laid Over']) expect(outcomeTone(o)).toBe('held')
    for (const o of ['Denied', 'Failed', 'Not approved', 'Approval denied']) expect(outcomeTone(o)).toBe('denied')
    for (const o of ['Discussion', 'Recommended for Approval', '', null]) expect(outcomeTone(o)).toBe('neutral')
    expect(outcomeLabel('Deferred')).toBe('On hold')
    expect(outcomeLabel('Not approved')).toBe('Not approved')
    expect(outcomeLabel(null)).toBeNull()
  })
  it('knows a vote that only runs the meeting', () => {
    for (const h of ['Adopt Committee Meeting Agenda', 'Approve Previous Committee Meeting Minutes', 'Approval of minutes', 'Adjournment']) expect(isProcedural(h)).toBe(true)
    for (const h of ['Approve consent agenda', 'Approve park budget', null]) expect(isProcedural(h)).toBe(false)
  })
})

describe('plain decision titles (#5093)', () => {
  it.each([
    ['Authorize Alcohol License Application Fee Increase Ordinance', 'The committee voted to approve and amend an ordinance increasing the initial application fee for a license to sell alcoholic beverages.', 'Alcohol license application fee increase'],
    ['Approve outdoor festival review ordinance substitute', null, 'Outdoor festival review'],
    ['Hold short-term rental multi-family ordinance', null, 'Short-term rental multi-family ordinance'],
    ['Approve ordinance on marketing and lobbying contracts over $25,000', null, 'Marketing and lobbying contracts over $25,000'],
    ['Substitute and conditionally approve donation to Foundation for AG Rose', null, 'Donation to Foundation for AG Rose'],
    ['Distance waiver removal for vape shop legislation', null, 'Distance waiver removal for vape shop legislation'],
    ['Amend noise ordinance', null, 'Amend noise ordinance'],
    ['Adopt budget', null, 'Adopt budget'],
  ])('%s', (headline, statement, plain) => {
    expect(plainDecisionTitle(headline, statement)).toBe(plain)
  })
  it('keeps names in capitals', () => {
    expect(plainDecisionTitle('Accept Donation for Linden Avenue Crosswalk Project', 'The committee accepted a donation for a crosswalk project on Linden Avenue.')).toBe('Donation for Linden Avenue Crosswalk Project')
    expect(plainDecisionTitle('Authorize Acquisition of Land for Bowen Forest Park Expansion', 'The committee approved the acquisition of land for park expansion and forest conservation.')).toBe('Acquisition of land for Bowen Forest Park Expansion')
  })
  it('never leaves a title half in capitals', () => {
    // "Underway" is in no sentence of the record, so nothing says whether it is a name: the title stays as recorded.
    expect(plainDecisionTitle('Skate Park Repairs Underway', 'Staff said repairs at the skate park have started.')).toBe('Skate Park Repairs Underway')
    expect(plainDecisionTitle('Medical Office Development', 'The board approved a medical office building.')).toBe('Medical Office Development')
    expect(plainDecisionTitle('Medical Office Expansion', 'The board approved the expansion of a medical office.')).toBe('Medical office expansion')
    // A name the sentence writes in capitals stays one.
    expect(plainDecisionTitle('Park Repairs on Testville Green', 'The council approved park repairs on the Testville Green.')).toBe('Park repairs on Testville Green')
  })
})

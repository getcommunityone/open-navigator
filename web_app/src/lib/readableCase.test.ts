import { describe, expect, it } from 'vitest'
import { isAllCaps, readableCase } from './readableCase'

describe('readableCase (#2589)', () => {
  it('turns an all-caps quote into sentence case', () => {
    expect(readableCase('WE DO NOT WANT THIS DATA CENTER. IT WILL RAISE OUR BILLS!')).toBe(
      'We do not want this data center. It will raise our bills!',
    )
  })

  it('keeps I and its contractions capitalized', () => {
    expect(readableCase("I THINK I'M RIGHT AND I'VE SAID SO")).toBe("I think I'm right and I've said so")
  })

  it('keeps acronyms that are not words, and lowers ones that are', () => {
    expect(readableCase('THE EPA AND THE HOA SAID IT IS FINE FOR US')).toBe('The EPA and the HOA said it is fine for us')
  })

  it('keeps <mark> tags and cases across them', () => {
    expect(readableCase('THE <mark>DATA CENTER</mark> VOTE. NEXT WEEK')).toBe('The <mark>data center</mark> vote. Next week')
  })

  it('leaves mixed-case and short text alone', () => {
    expect(readableCase('The Mayor said NO to the plan.')).toBe('The Mayor said NO to the plan.')
    expect(readableCase('NO VOTE')).toBe('NO VOTE')
    expect(readableCase(null)).toBeNull()
    expect(isAllCaps('ALL OF THIS IS CAPS')).toBe(true)
  })

  // #2913: a mixed-case speaker label inside capitals no longer hides the shouting.
  it('cases capitals around a mixed-case speaker label and keeps the label', () => {
    expect(readableCase('THIS ITEM. >> Sarah Baxter: IF YOU WOULD PLEASE DO A PRESENTATION.')).toBe(
      'This item. >> Sarah Baxter: If you would please do a presentation.',
    )
    expect(readableCase('ADMINISTERING IT. >>Testifier: THANK YOU. THOUSAND DOLLARS IS CHARGED')).toBe(
      'Administering it. >>Testifier: Thank you. Thousand dollars is charged',
    )
  })

  it('detects by letters in all-caps words', () => {
    expect(isAllCaps('>> Chair Okimoto: THANK YOU VERY MUCH DIRECTOR IRELAND.')).toBe(true)
    expect(isAllCaps('The Mayor said NO to the PLAN today.')).toBe(false)
    expect(isAllCaps('Sarah Baxter: OK')).toBe(false)
  })
})

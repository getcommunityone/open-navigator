import { describe, expect, it } from 'vitest'
import { heroPoints, plural, splitHeroPoints, storyHeroPoints } from './heroPoints'

// Test-only counts: nothing here is served by the app.
const lean = {
  public_against_meetings: 1234,
  public_against_states: 17,
  stopped_meetings: 42,
  disagreement_meetings: 9,
  disagreement_states: 4,
}
const speakers = { speakers_for: 100, speakers_against: 1900, speakers_question: 10, speakers_neutral: 5 }

describe('heroPoints', () => {
  it('builds three numbered points with thousands separators', () => {
    const p = heroPoints(lean, speakers)
    expect(p.map((x) => [x.n, x.icon, x.title])).toEqual([
      [1, 'quote', 'Where residents took a side on data centers'],
      [2, 'stop', 'Where a data center was tabled, denied or paused'],
      [3, 'scale', 'Where officials and speakers differed'],
    ])
    // Short, so it never repeats the title's basis line word for word (#1134).
    expect(p[0]!.line).toBe('1,234 meetings across 17 states where the public spoke against data centers.')
    expect(p[1]!.line).toBe('42 meetings tabled, denied or paused a data center.')
    expect(p[2]!.line).toBe('In 9 meetings across 4 states, officials were mostly for data centers and most public speakers against.')
  })

  it('uses singular forms for 1', () => {
    const p = heroPoints(
      { public_against_meetings: 1, public_against_states: 1, stopped_meetings: 1, disagreement_meetings: 1, disagreement_states: 1 },
      { speakers_against: 1 },
    )
    expect(p[0]!.line).toBe('1 meeting across 1 state where the public spoke against data centers.')
    expect(p[1]!.line).toBe('1 meeting tabled, denied or paused a data center.')
    expect(p[2]!.line).toBe('In 1 meeting across 1 state, officials were mostly for data centers and most public speakers against.')
  })

  it('leaves out points without data and renumbers', () => {
    const p = heroPoints({ ...lean, stopped_meetings: 0 }, speakers)
    expect(p.map((x) => [x.n, x.icon])).toEqual([
      [1, 'quote'],
      [2, 'scale'],
    ])
  })

  it('returns nothing when lean totals are null and no speakers are counted', () => {
    expect(heroPoints(null, null)).toEqual([])
    expect(heroPoints(null, { speakers_for: 0, speakers_against: 0 })).toEqual([])
  })

  it('uses the hand count, with its states, when the AI readings are missing', () => {
    const p = heroPoints(null, speakers, { speakerStates: 4 })
    expect(p).toHaveLength(1)
    expect(p[0]!.line).toBe('2,015 speakers counted by hand in 4 states: 1,900 against and 100 for.')
  })

  // #1134: a place's own figure where it has one, otherwise the national one marked "Nationally:".
  it("uses the place's own figures and marks national ones", () => {
    const p = heroPoints(lean, speakers, {
      place: { label: 'Arizona', lean: { public_against_meetings: 14, stopped_meetings: 0, disagreement_meetings: 1 }, speakers: null },
    })
    // Disagreement 1 is under the 5 a place's own figure needs (#4419), so it reads nationally.
    expect(p.map((x) => x.line)).toEqual([
      '14 meetings in Arizona where the public spoke against data centers.',
      'Nationally: 42 meetings tabled, denied or paused a data center.',
      'Nationally: In 9 meetings across 4 states, officials were mostly for data centers and most public speakers against.',
    ])
  })
  it("falls back to the place's hand count, then to the national reading", () => {
    const p = heroPoints(lean, speakers, { place: { label: 'Texas', lean: null, speakers: { speakers_for: 2, speakers_against: 7, speakers_neutral: 3 } } })
    expect(p[0]!.line).toBe('12 speakers counted by hand in Texas: 7 against and 2 for.')
    const q = heroPoints(lean, speakers, { place: { label: 'Tuscaloosa, Alabama', lean: { public_against_meetings: 0 }, speakers: null } })
    expect(q.every((x) => x.line.startsWith('Nationally: '))).toBe(true)
    // A place's own figure under 5 meetings is not used (#4419): 4 reads nationally, 5 is the place's.
    const r = heroPoints(lean, speakers, { place: { label: 'Tuscaloosa, Alabama', lean: { public_against_meetings: 4 }, speakers: null } })
    expect(r[0]!.line.startsWith('Nationally: 1,234 meetings')).toBe(true)
    const u = heroPoints(lean, speakers, { place: { label: 'Tuscaloosa, Alabama', lean: { public_against_meetings: 5 }, speakers: null } })
    expect(u[0]!.line).toBe('5 meetings in Tuscaloosa, Alabama where the public spoke against data centers.')
  })
})

describe('plural', () => {
  it('formats counts', () => {
    expect(plural(0, 'meeting')).toBe('0 meetings')
    expect(plural(1, 'state')).toBe('1 state')
    expect(plural(12345, 'speaker')).toBe('12,345 speakers')
  })
})

describe('splitHeroPoints: a state list holds only the state numbers (#1708)', () => {
  const place = { label: 'Texas', lean: { public_against_meetings: 14, stopped_meetings: 0, disagreement_meetings: 0 }, speakers: null }
  it('puts national fallbacks in a separate group, without the Nationally lead, and numbers each group', () => {
    const { own, across } = splitHeroPoints(heroPoints(lean, speakers, { place }))
    expect(own.map((x) => [x.n, x.line])).toEqual([[1, '14 meetings in Texas where the public spoke against data centers.']])
    expect(across.map((x) => [x.n, x.line])).toEqual([
      [1, '42 meetings tabled, denied or paused a data center.'],
      [2, 'In 9 meetings across 4 states, officials were mostly for data centers and most public speakers against.'],
    ])
    expect(own.some((x) => /nationally|across \d+ states/i.test(x.line))).toBe(false)
  })
  it('returns only the across group when the state has no figure of its own', () => {
    const { own, across } = splitHeroPoints(heroPoints(lean, speakers, { place: { label: 'Texas', lean: null, speakers: null } }))
    expect(own).toEqual([])
    expect(across).toHaveLength(3)
  })
  it('leaves national scope unchanged: everything is its own', () => {
    const flat = heroPoints(lean, speakers)
    const { own, across } = splitHeroPoints(flat)
    expect(across).toEqual([])
    expect(own).toEqual(flat)
  })
})


describe('storyHeroPoints reads the topic\'s readings for the map\'s meetings (#2077)', () => {
  // Test-only counts. The older positions response carries a wider set than the readings.
  const positions = {
    available: true,
    totals: speakers,
    lean_totals: lean,
    scope_lean_totals: { public_against_meetings: 300, stopped_meetings: 7, disagreement_meetings: 20 },
    by_state: [],
  } as never

  it('takes public-against and disagreement from the readings and says where "stopped" comes from', () => {
    const p = storyHeroPoints(positions, null, null, {
      national: { public_against_meetings: 55, public_against_states: 9, disagreement_meetings: 6, disagreement_states: 3 },
      place: null,
    })
    expect(p[0]!.line).toBe('55 meetings across 9 states where the public spoke against data centers.')
    expect(p[1]!.line).toBe('42 meetings tabled, denied or paused a data center (counted from recorded decisions, a different set from the map’s).')
    expect(p[2]!.line).toBe('In 6 meetings across 3 states, officials were mostly for data centers and most public speakers against.')
  })

  it('never falls back to the older set\'s count when the reading has none', () => {
    const p = storyHeroPoints(positions, null, null, { national: { public_against_meetings: 0, disagreement_meetings: null }, place: null })
    // The public-against point falls to the hand count (its own sentence names it), never to the older set's 1,234 meetings.
    expect(p[0]!.line).toMatch(/counted by hand/)
    expect(p.some((x) => x.line.includes('1,234'))).toBe(false)
    expect(p.map((x) => x.icon)).toEqual(['quote', 'stop'])
  })

  it('keeps the older counts when no reading is given', () => {
    expect(storyHeroPoints(positions, null, null)[0]!.line).toContain('1,234 meetings')
  })

  it('never claims the older audit-only for count when no reading is given (#4566)', () => {
    const withFor = { available: true, totals: speakers, lean_totals: { ...lean, public_for_meetings: 77 }, scope_lean_totals: { public_against_meetings: 300, public_for_meetings: 66 }, by_state: [] } as never
    const national = storyHeroPoints(withFor, null, null, null)
    expect(national[0]!.line).not.toContain(', and')
    expect(national.some((x) => x.line.includes('77'))).toBe(false)
    const placed = storyHeroPoints(withFor, withFor, 'Alabama', null)
    expect(placed.some((x) => x.line.includes('66') || x.line.includes('77'))).toBe(false)
  })
})

describe('heroPoints names the group whose readings it counts (#2103)', () => {
  const positions = { available: true, totals: speakers, lean_totals: lean, scope_lean_totals: null, by_state: [] } as never
  const read = (who?: 'public' | 'all' | 'council') => ({ who, national: { public_against_meetings: 55, public_against_states: 9 }, place: null })

  it('says the public for the public side, and by default', () => {
    expect(storyHeroPoints(positions, null, null, read('public'))[0]!.line).toBe('55 meetings across 9 states where the public spoke against data centers.')
    expect(heroPoints({ public_against_meetings: 4 }, null)[0]!.line).toBe('4 meetings where the public spoke against data centers.')
  })
  it('says the public or officials under side=all', () => {
    expect(storyHeroPoints(positions, null, null, read('all'))[0]!.line).toBe('55 meetings across 9 states where the public or officials spoke against data centers.')
  })
  it('says voting officials under side=council, for a place and nationally', () => {
    expect(storyHeroPoints(positions, null, null, read('council'))[0]!.line).toBe('55 meetings across 9 states where voting officials voted against data centers.')
    const p = heroPoints({ public_against_meetings: 9 }, null, { who: 'council', place: { label: 'Texas', lean: { public_against_meetings: 5 } } })
    expect(p[0]!.line).toBe('5 meetings in Texas where voting officials voted against data centers.')
  })
})

// #4566 (release review v1.0.0-rc.1): point 1 covers both sides, from one scope, and a thin hand count never leads.
describe('heroPoints shows both sides and a speaker basis (#4566)', () => {
  it('names the for side from the same national set, or says none is on record', () => {
    const p = heroPoints({ public_against_meetings: 171, public_for_meetings: 9 }, null)
    expect(p[0]!.title).toBe('Where residents took a side on data centers')
    expect(p[0]!.line).toBe('171 meetings where the public spoke against data centers, and 9 meetings where the public spoke for them.')
    const none = heroPoints({ public_against_meetings: 171, public_for_meetings: 0 }, null)
    expect(none[0]!.line).toBe('171 meetings where the public spoke against data centers, and none on record where the public spoke for them.')
    // Unknown (the set has no for count): the clause is left out, never "none".
    expect(heroPoints({ public_against_meetings: 171 }, null)[0]!.line).toBe('171 meetings where the public spoke against data centers.')
  })

  it("uses the place's own for count with the place's against count, never the national one", () => {
    const p = heroPoints({ public_against_meetings: 171, public_for_meetings: 9 }, null, {
      place: { label: 'Alabama', lean: { public_against_meetings: 6, public_for_meetings: 0 } },
    })
    expect(p[0]!.line).toBe('6 meetings in Alabama where the public spoke against data centers, and none on record where the public spoke for them.')
    expect(p[0]!.national).toBeUndefined()
  })

  it('titles each group in its own words', () => {
    expect(heroPoints({ public_against_meetings: 4 }, null, { who: 'all' })[0]!.title).toBe('Where residents or officials took a side on data centers')
    const c = heroPoints({ public_against_meetings: 4, public_for_meetings: 2 }, null, { who: 'council' })[0]!
    expect(c.title).toBe('How officials voted on data centers')
    expect(c.line).toBe('4 meetings where voting officials voted against data centers, and 2 meetings where voting officials voted for them.')
  })

  it('reads the for count from the topic readings, and leaves it out when the reading has none', () => {
    const positions = { available: true, totals: speakers, lean_totals: { ...lean, public_for_meetings: 77 }, scope_lean_totals: null, by_state: [] } as never
    const withFor = storyHeroPoints(positions, null, null, { national: { public_against_meetings: 171, public_for_meetings: 9 }, place: null })
    expect(withFor[0]!.line).toBe('171 meetings where the public spoke against data centers, and 9 meetings where the public spoke for them.')
    const without = storyHeroPoints(positions, null, null, { national: { public_against_meetings: 171 }, place: null })
    // Never the older set's 77.
    expect(without[0]!.line).toBe('171 meetings where the public spoke against data centers.')
  })

  it('a place with fewer than 10 hand-counted speakers gets the national point 1, marked national', () => {
    // Alabama on 2026-12-18: 4 against and 3 no side, and 2 public-against meetings (under the 5 a place needs).
    const p = heroPoints(lean, speakers, {
      place: { label: 'Alabama', lean: { public_against_meetings: 2 }, speakers: { speakers_against: 4, speakers_neutral: 3 } },
    })
    expect(p[0]!.line).toBe('Nationally: 1,234 meetings across 17 states where the public spoke against data centers.')
    expect(p[0]!.national).toBe(true)
  })
})

describe('no loaded words in the points (#4493, #4566)', () => {
  it('never says "sided against the public" or "pushed back"', () => {
    const all = [
      ...heroPoints({ ...lean, public_for_meetings: 3 }, speakers),
      ...heroPoints(lean, speakers, { place: { label: 'Georgia', lean: { public_against_meetings: 8, disagreement_meetings: 6 } } }),
    ].map((x) => `${x.title} ${x.line}`)
    for (const line of all) {
      expect(line).not.toMatch(/sided against the public|pushed back/i)
    }
  })
})

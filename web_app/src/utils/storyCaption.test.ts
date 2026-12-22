import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { CAPTION_COPY, DISAGREEMENT_MIN_MEETINGS, HATES_MIN_MEETINGS, LEAST_MIN_STATES, STATE_GAP_MIN_MEETINGS, captionFlags, captionSubhead, captionText, dataCenterTermMatchCount, phraseNote, pickCaption, storyStartLabel, type Caption } from './storyCaption'

// Test stand-ins: shapes of the caption-facts response, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const ga: StoryScope = { stateCode: 'GA', stateName: 'Georgia', city: null }
const az: StoryScope = { stateCode: 'AZ', stateName: 'Arizona', city: null }
const nc: StoryScope = { stateCode: 'NC', stateName: 'North Carolina', city: null }
const or: StoryScope = { stateCode: 'OR', stateName: 'Oregon', city: null }
const fl: StoryScope = { stateCode: 'FL', stateName: 'Florida', city: null }
const orl: StoryScope = { stateCode: 'FL', stateName: 'Florida', city: 'Orlando' }

const STATES = [
  { state_code: 'CA', state: 'California', meetings: 570, population: 39_000_000 },
  { state_code: 'NC', state: 'North Carolina', meetings: 317, population: 10_000_000 },
  { state_code: 'OR', state: 'Oregon', meetings: 268, population: 4_000_000 },
  { state_code: 'TN', state: 'Tennessee', meetings: 250, population: 7_000_000 },
  { state_code: 'FL', state: 'Florida', meetings: 40, population: 21_000_000 },
]

function facts(over: Partial<TopicCaptionFacts> = {}, scope: StoryScope = nat): TopicCaptionFacts {
  return {
    topic: 'x',
    topic_id: 1,
    scope: {
      level: scope.city ? 'city' : scope.stateCode ? 'state' : 'national',
      state_code: scope.stateCode ?? null,
      state: scope.stateName,
      city: scope.city,
    },
    meetings: 1000,
    states: STATES,
    top_state: 'CA',
    ratio_to_next: 1.8,
    place: null,
    places: null,
    speakers: null,
    lean_meetings: null,
    public_against_meetings: null,
    public_for_meetings: null,
    disagreement_meetings: null,
    disagreement_states: null,
    ...over,
  }
}

const ZERO = /\b0 /


// #2707: the state-gap rule is off on the site; the tests below exercise it switched on.
beforeEach(() => { captionFlags.gap = true })
afterEach(() => { captionFlags.gap = false })

describe('pickCaption (a) a count of public-against meetings with no share to test (#4419)', () => {
  it('nationally: confident public-against meetings at volume, plus the counted speakers', () => {
    const c = pickCaption(
      'data-centers',
      facts({ lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32, disagreement_meetings: 0, disagreement_states: 0, speakers: { for: 3, against: 18, question: 1, neutral: 7, states: 4 } }),
      nat,
    )
    expect(c.kind).toBe('neutral')
    // #4419: this legacy path has a count of public-against meetings but no share, so the title takes no side.
    expect(captionText(c, 'data centers')).toBe('What residents said about data centers in America.')
    expect(c.ai).toBe(true)
    expect(c.basis).toBe(
      "In 283 meetings across 32 states, the public mostly opposed data centers. 29 speakers counted by hand in 4 states: 18 against and 3 for.",
    )
  })

  it('uses the scope thresholds: 50 national, 10 state, 3 city', () => {
    expect(HATES_MIN_MEETINGS).toEqual({ national: 50, state: 10, city: 3 })
    expect(pickCaption('data-centers', facts({ public_against_meetings: 49 }), nat).kind).not.toBe('neutral')
    const g = pickCaption('data-centers', facts({ public_against_meetings: 10, lean_meetings: 118 }, ga), ga)
    expect(captionText(g, 'data centers')).toBe('What residents said about data centers in Georgia.')
    const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }
    const t = pickCaption('data-centers', facts({ public_against_meetings: 3 }, tus), tus)
    expect(captionText(t, 'data centers')).toBe('What residents said about data centers in Tuscaloosa, Alabama.')
    expect(pickCaption('data-centers', facts({ public_against_meetings: 2 }, tus), tus).kind).not.toBe('neutral')
  })

  it('counted speakers alone give no stance title (#1711), and never print a zero side', () => {
    const c = pickCaption('data-centers', facts({ speakers: { for: 0, against: 11, question: 1, neutral: 0 } }, az), az)
    expect(c.kind).not.toBe('neutral')
    expect(captionText(c, 'data centers')).not.toMatch(/hates|loves|oppos/)
    expect(c.basis).not.toMatch(ZERO)
  })

  it('ignores the unreliable "for" readings; every topic takes no side from a count alone', () => {
    expect(pickCaption('data-centers', facts({ public_for_meetings: 500 }), nat).kind).not.toBe('neutral')
    expect(captionText(pickCaption('pickleball', facts({ public_against_meetings: 60 }), nat), 'pickleball')).toBe('What residents said about pickleball in America.')
  })
})

describe('pickCaption (b) divided', () => {
  it('officials mostly for, most public speakers against, at volume (AI reading)', () => {
    const c = pickCaption('data-centers', facts({ lean_meetings: 1828, public_against_meetings: 20, disagreement_meetings: 23, disagreement_states: 10 }), nat)
    expect(c.kind).toBe('disagreement')
    expect(captionText(c, 'data centers')).toBe('America’s public and officials are divided on data centers.')
    expect(c.basis).toBe('In 23 meetings across 10 states, officials were mostly for data centers while most public speakers were against.')
    expect(c.ai).toBe(true)
  })

  it('in a state, and for another topic', () => {
    const c = pickCaption('guns', facts({ disagreement_meetings: 12, public_against_meetings: 40 }, ga), ga)
    expect(captionText(c, 'guns')).toBe('Georgia’s public and officials are divided on guns.')
    expect(c.basis).toBe('In 12 meetings in Georgia, officials were mostly for local limits on firearms while most public speakers were against them.')
  })

  it('or counted speakers split with both sides substantial', () => {
    const c = pickCaption('data-centers', facts({ speakers: { for: 14, against: 12, question: 0, neutral: 2 } }), nat)
    expect(captionText(c, 'data centers')).toBe('The public in America is divided on data centers.')
    expect(c.basis).toBe('28 speakers counted by hand: 14 for and 12 against.')
  })

  it('falls through below the minimum', () => {
    expect(pickCaption('data-centers', facts({ disagreement_meetings: DISAGREEMENT_MIN_MEETINGS - 1 }), nat).kind).toBe('state_gap')
  })
})

describe('pickCaption (c) state gap', () => {
  it('national: the state with the most meetings per 100,000 residents leads, with its rate', () => {
    // Oregon 268 / 4,000,000 = 6.7 per 100,000; Tennessee 250 / 7,000,000 = 3.6; California's 570 is the most meetings but 1.5.
    const c = pickCaption('short-term-rentals', facts(), nat)
    // National scope: the nation is the subject, so the scope selector never reads the top state (#1935).
    expect(c.place).toBe('America')
    expect(captionText(c, 'short-term rentals')).toBe('America’s most talkative state on short-term rentals is Oregon.')
    expect(c.basis).toBe(
      'America took up short-term rentals in 1,000 meetings. Ranked by meetings per 100,000 residents: 6.7 in Oregon. Then Tennessee, 3.6. Rates use Census ACS population. Counted from local meeting recordings and transcripts on record; how many meetings are on record varies by state.',
    )
  })

  it('national: a big state with the most meetings but a lower rate does not lead', () => {
    const states = [
      { state_code: 'CA', state: 'California', meetings: 731, population: 39_000_000 }, // 1.9 per 100,000
      { state_code: 'VT', state: 'Vermont', meetings: 61, population: 650_000 }, // 9.4 per 100,000
      { state_code: 'NC', state: 'North Carolina', meetings: 300, population: 10_000_000 }, // 3.0 per 100,000
    ]
    const c = pickCaption('animal-shelters', facts({ states, meetings: 7356 }), nat)
    expect(captionText(c, 'animal shelters')).toBe('America’s most talkative state on animal shelters is Vermont.')
    expect(c.basis).toMatch(/^America talked about animal shelters in 7,356 meetings\. Ranked by meetings per 100,000 residents: 9\.4 in Vermont\. Then North Carolina, 3\.0\. Rates use Census ACS population\. /)
    expect(captionText(c, 'animal shelters')).not.toContain('California')
  })

  it('national: a state under the minimum meetings never leads, even with a high rate', () => {
    const states = [
      { state_code: 'WY', state: 'Wyoming', meetings: STATE_GAP_MIN_MEETINGS - 1, population: 580_000 }, // 8.4 per 100,000, too few meetings
      { state_code: 'NC', state: 'North Carolina', meetings: 300, population: 10_000_000 }, // 3.0
      { state_code: 'OR', state: 'Oregon', meetings: 60, population: 4_000_000 }, // 1.5
    ]
    const c = pickCaption('guns', facts({ states }), nat)
    const text = captionText(c, 'gun control')
    expect(text).not.toContain('Wyoming')
    expect(c.basis).not.toContain('Wyoming')
    expect(text).toBe('America’s most talkative state on gun control is North Carolina.')
  })

  it('national: a state with no population on record is left out, never given an estimate', () => {
    const states = [
      { state_code: 'TX', state: 'Texas', meetings: 900, population: null },
      { state_code: 'NC', state: 'North Carolina', meetings: 300, population: 10_000_000 }, // 3.0
      { state_code: 'OR', state: 'Oregon', meetings: 100, population: 4_000_000 }, // 2.5
      { state_code: 'TN', state: 'Tennessee', meetings: 60, population: 7_000_000 }, // 0.9
    ]
    const c = pickCaption('guns', facts({ states }), nat)
    // 3.0 vs 2.5 is a near tie (under 1.25x), and both clearly lead Tennessee.
    expect(captionText(c, 'gun control')).not.toContain('Texas')
    expect(c.basis).not.toContain('Texas')
    expect(captionText(c, 'gun control')).toBe('America’s most talkative states on gun control are North Carolina and Oregon.')
  })

  it('national: fewer than two states with a population leaves no state gap', () => {
    const states = [
      { state_code: 'TX', state: 'Texas', meetings: 900, population: null },
      { state_code: 'NC', state: 'North Carolina', meetings: 300, population: 10_000_000 },
    ]
    expect(pickCaption('guns', facts({ states }), nat).kind).toBe('volume')
  })

  it('national: "more than twice" is no longer said, only the rate', () => {
    const states = [
      { state_code: 'WA', state: 'Washington', meetings: 105, population: 7_700_000 }, // 1.4
      { state_code: 'OR', state: 'Oregon', meetings: 228, population: 4_200_000 }, // 5.4
    ]
    expect(captionText(pickCaption('license-plate-readers', facts({ states }), nat), 'Flock and license plate readers')).toBe(
      'America’s most talkative state on Flock and license plate readers is Oregon.',
    )
  })

  it('national: a near tie on rates names both states with their rates, and the third in the basis', () => {
    const states = [
      { state_code: 'CA', state: 'California', meetings: 659, population: 10_000_000 }, // 6.6
      { state_code: 'NC', state: 'North Carolina', meetings: 585, population: 10_000_000 }, // 5.9
      { state_code: 'SD', state: 'South Dakota', meetings: 239, population: 9_000_000 }, // 2.7
    ]
    const c = pickCaption('guns', facts({ states }), nat)
    expect(captionText(c, 'gun control')).toBe('America’s most talkative states on gun control are California and North Carolina.')
    expect(c.place).toBe('America')
    expect(c.basis).toMatch(/^America took up firearms in 1,000 meetings\. Ranked by meetings per 100,000 residents: 6\.6 in California, 5\.9 in North Carolina\. Then South Dakota, 2\.7\. Rates use Census ACS population\. /)
  })

  it('national: a near tie that does not clearly lead the third state gives no state gap', () => {
    const states = [
      { state_code: 'CA', state: 'California', meetings: 660, population: 10_000_000 }, // 6.6
      { state_code: 'NC', state: 'North Carolina', meetings: 600, population: 10_000_000 }, // 6.0
      { state_code: 'OR', state: 'Oregon', meetings: 600, population: 10_000_000 }, // 6.0
    ]
    expect(pickCaption('guns', facts({ states }), nat).kind).toBe('volume')
  })

  it('national: an exact tie on rates reads "each"', () => {
    const states = [
      { state_code: 'MI', state: 'Michigan', meetings: 60, population: 1_000_000 },
      { state_code: 'WA', state: 'Washington', meetings: 120, population: 2_000_000 },
      { state_code: 'CA', state: 'California', meetings: 37, population: 10_000_000 },
    ]
    expect(captionText(pickCaption('water-fluoridation', facts({ states }), nat), 'water fluoridation')).toBe(
      'America’s most talkative states on water fluoridation are Michigan and Washington.',
    )
  })

  it('state: the top state by rate, and a ranked state, state the rank in plain words, no rate', () => {
    expect(captionText(pickCaption('short-term-rentals', facts({ meetings: 268 }, or), or), 'short-term rentals')).toBe(
      'Oregon talks about short-term rentals more than any other state.',
    )
    expect(captionText(pickCaption('short-term-rentals', facts({ meetings: 250 }, { stateCode: 'TN', stateName: 'Tennessee', city: null }), { stateCode: 'TN', stateName: 'Tennessee', city: null }), 'short-term rentals')).toBe(
      'Tennessee talks about short-term rentals the second most of any state.',
    )
    const c = pickCaption('short-term-rentals', facts({ meetings: 317 }, nc), nc)
    expect(captionText(c, 'short-term rentals')).toBe('North Carolina talks about short-term rentals the third most of any state.')
    expect(c.basis).toMatch(/^North Carolina took up short-term rentals in 317 meetings\. Ranked by meetings per 100,000 residents: 3\.2 in North Carolina\. Ahead: Oregon \(6\.7\), Tennessee \(3\.6\)\. Rates use Census ACS population\. /)
  })

  it('state: the state with the most meetings is not named the top when its rate is lower', () => {
    const ca: StoryScope = { stateCode: 'CA', stateName: 'California', city: null }
    // California has 570 meetings, the most, but is 4th by rate: no rank is stated for it.
    expect(pickCaption('short-term-rentals', facts({ meetings: 570 }, ca), ca).kind).toBe('volume')
  })

  it('state: a state with no population on record, or under the minimum meetings, gets no rank', () => {
    const states = [
      { state_code: 'OR', state: 'Oregon', meetings: 268, population: 4_000_000 },
      { state_code: 'NC', state: 'North Carolina', meetings: 317, population: null },
      { state_code: 'TN', state: 'Tennessee', meetings: 250, population: 7_000_000 },
    ]
    expect(pickCaption('short-term-rentals', facts({ meetings: 317, states }, nc), nc).kind).toBe('volume')
    expect(pickCaption('short-term-rentals', facts({ meetings: 40 }, fl), fl).kind).toBe('volume')
  })

  it('city: more than any other place in the state', () => {
    const places = [
      { name: 'Orlando', meetings: 13 },
      { name: 'Titusville', meetings: 9 },
    ]
    const c = pickCaption('short-term-rentals', facts({ meetings: 13, place: 'Orlando', places }, orl), orl)
    expect(captionText(c, 'short-term rentals')).toBe('Orlando, Florida talks about short-term rentals more than any other place in Florida.')
  })
})

describe('pickCaption (d) volume and (e) question', () => {
  it('plain volume when no state difference stands out', () => {
    const c = pickCaption('short-term-rentals', facts({ meetings: 40 }, fl), fl)
    expect(c.kind).toBe('volume')
    expect(captionText(c, 'short-term rentals')).toBe('Florida took up short-term rentals in 40 meetings.')
  })

  it('the question with no meetings, no facts, or a guide', () => {
    expect(pickCaption('short-term-rentals', facts({ meetings: 0, states: [] }), nat).kind).toBe('question')
    expect(pickCaption('short-term-rentals', null, nat).kind).toBe('question')
    const guide = pickCaption('starting-a-nonprofit', facts(), fl)
    expect(captionText(guide, CAPTION_COPY['starting-a-nonprofit']!.topic)).toBe('What does it take to start a nonprofit in Florida?')
  })

  it('never uses facts for another scope than the one shown', () => {
    const c = pickCaption('data-centers', facts({ public_against_meetings: 37 }, ga), fl)
    expect(c.kind).toBe('question')
    // #2713: the question has an ⓘ, but it carries no number and nothing from the other scope.
    expect(c.basis).toMatch(/^Not enough recorded meetings in Florida/)
    expect(c.basis).not.toMatch(/\d/)
    expect(c.basis).not.toContain('Georgia')
  })

  it('missing optional data falls through instead of reading as zero', () => {
    expect(pickCaption('data-centers', facts({ speakers: null, disagreement_meetings: null, public_against_meetings: null }), nat).kind).toBe('state_gap')
  })

  it('no caption or basis states a zero', () => {
    const cases: [string, TopicCaptionFacts, StoryScope][] = [
      ['data-centers', facts({ public_against_meetings: 283, disagreement_meetings: 0, speakers: { for: 0, against: 18, question: 0, neutral: 0 } }), nat],
      ['data-centers', facts({ disagreement_meetings: 11, disagreement_states: 0 }, ga), ga],
      ['data-centers', facts({ speakers: { for: 12, against: 12, question: 0, neutral: 0 } }), nat],
    ]
    for (const [k, f, s] of cases) {
      const c = pickCaption(k, f, s)
      expect(captionText(c, 'x')).not.toMatch(ZERO)
      expect(c.basis ?? '').not.toMatch(ZERO)
    }
  })
})

// #1134: the line under the caption speaks only for the caption's scope.
describe('captionSubhead', () => {
  const al = { stateCode: 'AL', stateName: 'Alabama', city: null }
  const tus = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }
  const cap = (kind: Caption['kind']): Caption => ({ kind, template: [], place: 'x', basis: null, ai: false })
  // #1781: the story's own national line ("... a fever pitch of data center opposition") was written for "hates". The
  // sentiment title reads "mostly opposes" (#1711), so it gets the plain line, for the nation as for a state.
  it('gives the neutral title the plain line on how the readings lean, for the nation as for a state (#4419)', () => {
    expect(captionSubhead(cap('neutral'), 'data-centers', { stateName: null, city: null })).toBe("How the public leaned on data centers at local meetings, read from each meeting's transcript.")
    expect(captionSubhead(cap('neutral'), 'data-centers', al)).toBe("How the public leaned on data centers at local meetings in Alabama, read from each meeting's transcript.")
  })
  it('names the place for every other kind, and nothing for the question', () => {
    expect(captionSubhead(cap('volume'), 'data-centers', tus)).toBe('Where data centers came up at local meetings in Tuscaloosa, Alabama, in the words said there.')
    expect(captionSubhead(cap('disagreement'), 'data-centers', al)).toBe(
      "At local meetings in Alabama, the public and officials don't always land on the same side of data centers.",
    )
    expect(captionSubhead(cap('question'), 'data-centers', al)).toBeNull()
  })
})

describe('the title says what the map shows (#1182)', () => {
  const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }
  const al: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: null }
  const NATIONAL_RED = { level: 'national' as const, state_code: null, state: null, lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32, disagreement_meetings: 23 }
  const STATE_THIN = { level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 71, public_against_meetings: 6, public_against_states: 1, disagreement_meetings: 0 }
  const STATE_RED = { ...STATE_THIN, public_against_meetings: 12 }

  it('a national red map from a count alone (no share to test): the title takes no side (#4419)', () => {
    const c = pickCaption('data-centers', facts({ lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32 }), nat)
    expect(captionText(c, 'data centers')).toBe('What residents said about data centers in America.')
  })

  it('a city with thin readings in a red state: with no counts to gate on, the place keeps its own volume title (#4419)', () => {
    const c = pickCaption('data-centers', facts({ meetings: 2, lean_meetings: 2, public_against_meetings: 0, wider: [STATE_RED, NATIONAL_RED] }, tus), tus)
    expect(c.kind).toBe('volume')
    expect(c.widerPlace).toBeUndefined()
    expect(captionText(c, 'data centers')).toBe('Tuscaloosa, Alabama has 2 meetings whose records mention data centers.')
  })

  // #1316 (owner, 27 Nov 2026) supersedes the national fallback here: the step-up chain ends at the state, so a thin state
  // (or a place in it) keeps its own title and never shows "America …".
  it('a thin state too: the place keeps its own title, never America (#1316)', () => {
    const c = pickCaption('data-centers', facts({ meetings: 2, lean_meetings: 2, public_against_meetings: 0, wider: [STATE_THIN, NATIONAL_RED] }, tus), tus)
    expect(captionText(c, 'data centers')).toBe('Tuscaloosa, Alabama has 2 meetings whose records mention data centers.')
    expect(c.widerPlace).toBeUndefined()
    const s = pickCaption('data-centers', facts({ meetings: 71, lean_meetings: 71, public_against_meetings: 6, wider: [NATIONAL_RED] }, al), al)
    expect(captionText(s, 'data centers')).not.toMatch(/^America/)
    const none = pickCaption('data-centers', facts({ meetings: 2, lean_meetings: null, public_against_meetings: null, wider: [NATIONAL_RED] }, tus), tus)
    expect(captionText(none, 'data centers')).not.toMatch(/^America/)
    // A state name missing from the API's broader entry comes from the scope, never a bare code.
  })

  it("the place's own reading still wins when it passes", () => {
    const c = pickCaption('data-centers', facts({ public_against_meetings: 3, wider: [STATE_RED, NATIONAL_RED] }, tus), tus)
    expect(captionText(c, 'data centers')).toBe('What residents said about data centers in Tuscaloosa, Alabama.')
  })

  it('no broader reading passes: the place keeps its own volume title', () => {
    const c = pickCaption('data-centers', facts({ meetings: 2, public_against_meetings: 0, wider: [STATE_THIN] }, tus), tus)
    expect(c.kind).toBe('volume')
  })

  it('a count of public-against meetings with no share states the count in the basis, never a side (#1190, #4419)', () => {
    const c = pickCaption('water-fluoridation', facts({ lean_meetings: 526, public_against_meetings: 81, public_against_states: 19 }), nat)
    expect(captionText(c, 'water fluoridation')).toBe('What residents said about water fluoridation in America.')
    expect(captionText(c, 'water fluoridation')).not.toMatch(/hates|lean/)
    expect(c.basis).toBe("In 81 meetings across 19 states, the public mostly opposed water fluoridation.")
    const g = pickCaption('guns', facts({ public_against_meetings: 400 }), nat)
    expect(captionText(g, 'firearms')).toBe('What residents said about firearms in America.')
    expect(g.basis).toBe("In 400 meetings nationwide, the public mostly opposed local limits on firearms.")
    const az: StoryScope = { stateCode: 'AZ', stateName: 'Arizona', city: null }
    const r = pickCaption('short-term-rentals', facts({ public_against_meetings: 12 }, az), az)
    expect(captionText(r, 'short-term rentals')).toBe('What residents said about short-term rentals in Arizona.')
    const w = pickCaption('short-term-rentals', facts({ meetings: 40, public_against_meetings: 1, wider: [{ ...NATIONAL_RED, public_against_meetings: 60 }] }, fl), fl)
    // #1316: Florida is the scope chosen, so it keeps its own title rather than America's.
    expect(captionText(w, 'short-term rentals')).toBe('Florida took up short-term rentals in 40 meetings.')
  })

  it('plain wording edge cases: one meeting, one state, and counted speakers alone never make a plain title (#1190)', () => {
    const tusc: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }
    const one = pickCaption('water-fluoridation', facts({ public_against_meetings: 3, lean_meetings: 4 }, tusc), tusc)
    expect(captionText(one, 'water fluoridation')).toBe('What residents said about water fluoridation in Tuscaloosa, Alabama.')
    const w = pickCaption('water-fluoridation', facts({ meetings: 1, lean_meetings: 1, public_against_meetings: 0, wider: [{ ...NATIONAL_RED, public_against_meetings: 50, public_against_states: 1 }] }, tusc), tusc)
    // #1316: a city never borrows the country's title.
    expect(captionText(w, 'water fluoridation')).toBe('Tuscaloosa, Alabama took up water fluoridation in 1 meeting.')
    const sp = pickCaption('water-fluoridation', facts({ meetings: 30, public_against_meetings: 2, speakers: { for: 1, against: 40, question: 0, neutral: 0, states: 3 } }), nat)
    expect(sp.kind).not.toBe('neutral')
  })
})

describe('storyStartLabel (#1182)', () => {
  it('names the topic, and the place unless national', () => {
    expect(storyStartLabel('data-centers', 'Tuscaloosa, Alabama')).toBe('Start the data center story for Tuscaloosa, Alabama')
    expect(storyStartLabel('license-plate-readers', 'National')).toBe('Start the license plate cameras story')
    expect(storyStartLabel('homelessness', 'Georgia', 'Homelessness and shelters')).toBe('Start the homelessness and shelters story for Georgia')
  })
})

describe('no "AI reading" in caption copy (#1222, owner 2026-11-26)', () => {
  it('titles, bases and subheads never say "AI reading"', () => {
    const scopes: StoryScope[] = [{ stateName: null, city: null }, { stateCode: 'AL', stateName: 'Alabama', city: null }, { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }]
    const shapes = [
      { lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32, disagreement_meetings: 23, disagreement_states: 10 },
      { lean_meetings: 1828, public_against_meetings: 20, disagreement_meetings: 23, disagreement_states: 10 },
    ]
    for (const sc of scopes) for (const f of shapes) for (const k of ['data-centers', 'guns', 'water-fluoridation']) {
      const c = pickCaption(k, facts(f, sc), sc)
      for (const line of [captionText(c, k), c.basis ?? '', captionSubhead(c, k, sc) ?? '']) expect(line).not.toMatch(/AI read/)
    }
  })
})

describe('the basis tells "read" from "where it came up" (#1705)', () => {
  const read = { public_against_meetings: 283, public_for_meetings: 20, public_split_meetings: 30, public_silent_meetings: 1495, lean_meetings: 1828 }
  it('says both counts when they differ', () => {
    const c = pickCaption('data-centers', facts({ ...read, meetings: 1859 }), nat)
    expect(c.basis).toContain('The public spoke on data centers in 333 of 1,828 meetings read nationwide')
    expect(c.basis).toContain("31 of 1,859 aren't read yet.")
  })
  it('keeps the sentence as it is when the two are equal', () => {
    const c = pickCaption('data-centers', facts({ ...read, meetings: 1828 }), nat)
    expect(c.basis).toContain('in 333 of 1,828 meetings read nationwide')
    expect(c.basis).not.toContain("aren't read yet")
  })
})

// #2464: conclusion-first titles: rising fastest, the most, the least. Test stand-ins, not warehouse figures.
describe('conclusion headlines (#2464)', () => {
  // The rising rule is off by default until #2620 (#2676); these cases test it switched on.
  beforeEach(() => { captionFlags.rising = true })
  afterEach(() => { captionFlags.rising = false })
  const oh: StoryScope = { stateCode: 'OH', stateName: 'Ohio', city: null }
  const tx: StoryScope = { stateCode: 'TX', stateName: 'Texas', city: null }
  // TX: 3.0% of recorded meetings this year, 1.25% last year (2.4 times). OH: 9.0% from 5.0% (up 80%). NC: flat.
  const YEARS: Record<string, Partial<TopicCaptionFacts['states'][number]>> = {
    TX: { meetings_this_year: 120, recorded_this_year: 4000, meetings_last_year: 40, recorded_last_year: 3200 },
    OH: { meetings_this_year: 90, recorded_this_year: 1000, meetings_last_year: 50, recorded_last_year: 1000 },
    NC: { meetings_this_year: 60, recorded_this_year: 2000, meetings_last_year: 60, recorded_last_year: 2000 },
  }
  const RISING_STATES = [
    { state_code: 'TX', state: 'Texas', meetings: 400, population: 30_000_000, ...YEARS.TX },
    { state_code: 'OH', state: 'Ohio', meetings: 300, population: 11_800_000, ...YEARS.OH },
    { state_code: 'NC', state: 'North Carolina', meetings: 317, population: 10_000_000, ...YEARS.NC },
    { state_code: 'OR', state: 'Oregon', meetings: 268, population: 4_000_000 },
  ]
  const yearFacts = (over: Partial<TopicCaptionFacts> = {}, scope: StoryScope = nat) =>
    facts({ states: RISING_STATES, this_year: '2026', last_year: '2025', ...over }, scope)

  it('national rising: the fastest-rising state, by share of recorded meetings, with a clear lead', () => {
    const c = pickCaption('short-term-rentals', yearFacts(), nat)
    expect(c.kind).toBe('state_rising')
    expect(c.place).toBe('America')
    expect(c.template[0]).toBe('In the last year ')
    expect(c.template[1]).toEqual({ blank: 'place' })
    expect(captionText(c, 'short-term rentals')).toBe('In the last year America’s fastest-rising state on short-term rentals is Texas: up 2.4 times on last year.')
    expect(c.basis).toMatch(
      /^Texas's meetings on short-term rentals were 3\.0% of its recorded meetings in 2026 so far \(120 of 4,000\), up from 1\.3% in 2025 \(40 of 3,200\)\. Next fastest: Ohio, up 80%\. Compared as a share/,
    )
  })

  it('national rising: the "i" method gives the shares, their ratio and the rounded headline (#2597)', () => {
    const c = pickCaption('short-term-rentals', yearFacts(), nat)
    expect(c.method).toBe(
      "Texas: short-term rentals came up in 120 of 4,000 recorded meetings in 2026 so far (3.0%), against 40 of 3,200 in 2025 (1.3%). Dividing the first share by the second, before rounding, gives 2.4, so up 2.4 times. We compare shares of recorded meetings, so more recordings don't count as growth.",
    )
  })

  it('state rising under 2x: the method says "so up N%"', () => {
    const states = RISING_STATES.map((s) => (s.state_code === 'OH' ? { ...s, meetings_this_year: 90, recorded_this_year: 1000 } : s))
    const c = pickCaption('short-term-rentals', yearFacts({ states }, oh), oh)
    expect(c.kind).toBe('state_rising')
    expect(c.method).toMatch(/^Ohio: short-term rentals came up in 90 of 1,000 recorded meetings in 2026 so far \(9\.0%\), against .* gives 1\.\d\d, so up \d+%\. We compare shares/)
  })

  it('national rising: no clear lead over the next state falls through to the most per capita', () => {
    const states = RISING_STATES.map((s) => (s.state_code === 'OH' ? { ...s, meetings_this_year: 125, recorded_this_year: 1000 } : s))
    // OH now 2.5 times, TX 2.4: under RISING_MIN_LEAD apart.
    expect(pickCaption('short-term-rentals', yearFacts({ states }), nat).kind).toBe('state_gap')
  })

  it('no trend without both years: a missing year, or a rise from too few meetings, says nothing about rising', () => {
    const missing = RISING_STATES.map((s) => (s.state_code === 'TX' ? { ...s, meetings_last_year: null, recorded_last_year: null } : s))
    expect(pickCaption('short-term-rentals', yearFacts({ states: missing }, tx), tx).kind).not.toBe('state_rising')
    const thin = RISING_STATES.map((s) => (s.state_code === 'OH' ? { ...s, meetings_this_year: STATE_GAP_MIN_MEETINGS - 1 } : s))
    expect(pickCaption('short-term-rentals', yearFacts({ states: thin }, oh), oh).kind).not.toBe('state_rising')
    // An older server sends no year counts: today's titles.
    expect(pickCaption('short-term-rentals', facts(), nat).kind).toBe('state_gap')
  })

  it('more recordings are not growth: a count that doubles with the recordings base is flat', () => {
    const states = RISING_STATES.map((s) =>
      s.state_code === 'OH' ? { ...s, meetings_this_year: 100, recorded_this_year: 2000, meetings_last_year: 50, recorded_last_year: 1000 } : s,
    )
    expect(pickCaption('short-term-rentals', yearFacts({ states, meetings: 300 }, oh), oh).kind).not.toBe('state_rising')
  })

  it('state rising: the state is talking about it more and more, with the rise', () => {
    const c = pickCaption('short-term-rentals', yearFacts({ meetings: 300 }, oh), oh)
    expect(c.kind).toBe('state_rising')
    expect(c.place).toBe('Ohio')
    expect(captionText(c, 'short-term rentals')).toBe('Ohio is talking about short-term rentals more and more: up 80% on last year.')
    expect(c.basis).toMatch(/^Ohio's meetings on short-term rentals were 9\.0% of its recorded meetings in 2026 so far \(90 of 1,000\), up from 5\.0% in 2025 \(50 of 1,000\)\./)
  })

  it('a city never borrows its state rise', () => {
    const col: StoryScope = { stateCode: 'OH', stateName: 'Ohio', city: 'Columbus' }
    expect(pickCaption('short-term-rentals', yearFacts({ meetings: 4, place: 'Columbus', places: [{ name: 'Columbus', meetings: 4 }] }, col), col).kind).toBe('volume')
  })

  it('a count of public-against meetings outranks a rise', () => {
    const c = pickCaption('data-centers', yearFacts({ lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32 }), nat)
    expect(c.kind).toBe('neutral')
  })

  // 50 states, each with a population; Ohio has the lowest rate and enough meetings of its own.
  const FIFTY = Array.from({ length: 50 }, (_, i) => ({
    state_code: i === 0 ? 'OH' : `S${i}`,
    state: i === 0 ? 'Ohio' : `State ${i}`,
    meetings: i === 0 ? 60 : 100 + i,
    population: 10_000_000,
  }))

  it('state least: talks about it less than any other state, only when every state is ranked', () => {
    const c = pickCaption('pickleball', facts({ states: FIFTY, meetings: 60 }, oh), oh)
    expect(c.kind).toBe('state_least')
    expect(captionText(c, 'pickleball')).toBe('Ohio talks about pickleball less than any other state.')
    expect(c.basis).toMatch(/^Ohio brought up pickleball in 60 meetings\. Ranked by meetings per 100,000 residents: 0\.6 in Ohio, the lowest of 50 states\. Next lowest: State 1, 1\.0\. Rates use Census ACS population\./)
    // Fewer than LEAST_MIN_STATES listed: a missing state could be lower, so nothing is claimed.
    expect(pickCaption('pickleball', facts({ states: FIFTY.slice(0, LEAST_MIN_STATES - 1), meetings: 60 }, oh), oh).kind).toBe('volume')
    // A state without a population on record leaves the rank unknown.
    const gap = FIFTY.map((s, i) => (i === 7 ? { ...s, population: null } : s))
    expect(pickCaption('pickleball', facts({ states: gap, meetings: 60 }, oh), oh).kind).toBe('volume')
  })

  it('state most: conclusion first, the count in the basis', () => {
    const c = pickCaption('short-term-rentals', facts({ meetings: 268 }, or), or)
    expect(captionText(c, 'short-term rentals')).toBe('Oregon talks about short-term rentals more than any other state.')
    expect(c.basis).toMatch(/^Oregon took up short-term rentals in 268 meetings\. Ranked by meetings per 100,000 residents: 6\.7 in Oregon\./)
  })

  it('no title says "population" or "per 100,000"; the basis keeps the rate and its source', () => {
    const cases: [string, TopicCaptionFacts, StoryScope][] = [
      ['short-term-rentals', facts(), nat],
      ['guns', facts({ states: STATES.slice(0, 3).map((s) => ({ ...s, population: 10_000_000 })) }), nat],
      ['short-term-rentals', facts({ meetings: 268 }, or), or],
      ['short-term-rentals', facts({ meetings: 317 }, nc), nc],
      ['short-term-rentals', yearFacts(), nat],
      ['short-term-rentals', yearFacts({ meetings: 300 }, oh), oh],
      ['pickleball', facts({ states: FIFTY, meetings: 60 }, oh), oh],
      ['short-term-rentals', facts({ meetings: 13, place: 'Orlando', places: [{ name: 'Orlando', meetings: 13 }, { name: 'Titusville', meetings: 9 }] }, orl), orl],
      ['short-term-rentals', facts({ meetings: 40 }, fl), fl],
    ]
    const kinds = new Set<string>()
    for (const [k, f, s] of cases) {
      const c = pickCaption(k, f, s)
      kinds.add(c.kind)
      const text = captionText(c, CAPTION_COPY[k]?.topic ?? k)
      expect(text).not.toMatch(/population/i)
      expect(text).not.toMatch(/per 100,000/)
      if (c.kind === 'state_gap' && !s.city) expect(c.basis).toContain('Rates use Census ACS population.')
    }
    expect([...kinds].sort()).toEqual(['state_gap', 'state_least', 'state_rising', 'volume'])
  })

  it('captionSubhead covers the new kinds', () => {
    const cap = (kind: Caption['kind']): Caption => ({ kind, template: [], place: 'x', basis: null, ai: false })
    expect(captionSubhead(cap('state_rising'), 'pickleball', oh)).toBe('Where pickleball came up at local meetings in Ohio, in the words said there.')
    expect(captionSubhead(cap('state_least'), 'pickleball', oh)).toBe('Where pickleball came up at local meetings in Ohio, in the words said there.')
  })
})

describe('rising headlines are off by default (#2676)', () => {
  it('the switch starts off', () => {
    expect(captionFlags.rising).toBe(false)
  })
})

describe('state-gap headlines are off by default (#2707)', () => {
  it('ships with the flag off and falls back to the volume headline', () => {
    captionFlags.gap = false
    const c = pickCaption('data-centers', facts({ speakers: null, disagreement_meetings: null, public_against_meetings: null }), nat)
    expect(c.kind).not.toBe('state_gap')
    expect(c.kind).not.toBe('state_least')
    expect(c.kind).toBe('volume')
  })
})

describe('every headline has an ⓘ with its details (#2713)', () => {
  beforeEach(() => { captionFlags.gap = false }) // as shipped (#2707)
  const withYear = (states: TopicCaptionFacts['states']) => facts({ speakers: null, disagreement_meetings: null, public_against_meetings: null, states, this_year: '2026' })

  it('the volume ⓘ gives the count, this year out of the meetings on record, and that it is a floor', () => {
    const c = pickCaption('data-centers', withYear([
      { state_code: 'OH', state: 'Ohio', meetings: 120, population: 11_800_000, meetings_this_year: 30, recorded_this_year: 400 },
      { state_code: 'TX', state: 'Texas', meetings: 80, population: 30_000_000, meetings_this_year: 10, recorded_this_year: 100 },
    ]), nat)
    expect(c.kind).toBe('volume')
    expect(c.basis).toContain('In 2026 so far: 40 of the 500 meetings on record nationwide (8%).')
    expect(c.basis).toContain('This is a floor')
  })

  it('leaves the share out below the floors, and for a city (its figures would be the state\'s)', () => {
    const thin = pickCaption('data-centers', withYear([{ state_code: 'OH', state: 'Ohio', meetings: 120, population: 11_800_000, meetings_this_year: 2, recorded_this_year: 15 }]), nat)
    expect(thin.basis).not.toContain('so far')
    expect(thin.basis).toContain('This is a floor')
  })

  it('the question ⓘ is never empty', () => {
    const c = pickCaption('data-centers', facts({ meetings: 0, speakers: null, disagreement_meetings: null, public_against_meetings: null, states: [] }), nat)
    expect(c.kind).toBe('question')
    expect(c.basis).toBeTruthy()
  })
})

// #1776: the ⓘ says what makes a meeting count, with the topic's phrases, when the API sends them.
describe('phraseNote and the count captions', () => {
  it('lists the phrases, quoted, joined with "or"', () => {
    expect(phraseNote({ phrases: ['speed limit', 'school zone', 'traffic calming'] })).toBe(
      'A meeting counts when its transcript uses one of these phrases: \u201cspeed limit\u201d, \u201cschool zone\u201d or \u201ctraffic calming\u201d.',
    )
    expect(phraseNote({ phrases: ['vision zero'] })).toBe('A meeting counts when its transcript uses this phrase: \u201cvision zero\u201d.')
  })

  it('says nothing when no phrases are sent (data centers, an older API)', () => {
    expect(phraseNote({ phrases: null })).toBeNull()
    expect(phraseNote({})).toBeNull()
    expect(phraseNote({ phrases: [' ', ''] })).toBeNull()
  })

  it('a volume caption names the phrases instead of "transcripts that name it"', () => {
    const states = [
      { state_code: 'TX', state: 'Texas', meetings: 900, population: null },
      { state_code: 'NC', state: 'North Carolina', meetings: 300, population: 10_000_000 },
    ]
    const c = pickCaption('guns', facts({ states, phrases: ['gun violence', 'firearm'] }), nat)
    expect(c.kind).toBe('volume')
    expect(c.basis).toContain('A meeting counts when its transcript uses one of these phrases: \u201cgun violence\u201d or \u201cfirearm\u201d.')
    expect(c.basis).not.toContain('transcripts that name it')
    const old = pickCaption('guns', facts({ states }), nat)
    expect(old.basis).toContain('transcripts that name it')
  })

  it('a state ranking caption carries the phrases before the coverage sentence', () => {
    const c = pickCaption('guns', facts({ phrases: ['gun violence'] }), nat)
    expect(c.kind).not.toBe('volume')
    expect(c.basis).toContain('this phrase: \u201cgun violence\u201d. Counted from local meeting recordings')
  })
})

describe('data-center term-match counts (#3012)', () => {
  const al: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: null }

  it('says the count is meetings whose records mention data centers when caption facts use the wider set', () => {
    const c = pickCaption(
      'data-centers',
      facts({
        meetings: 109,
        reading: 'v4',
        v1_basis: { source: 'meetings whose records mention data centers', meetings: 109, covers: ['speakers'] },
        lean_meetings: 2,
        public_against_meetings: 0,
      }, al),
      al,
    )
    expect(c.kind).toBe('volume')
    expect(captionText(c, 'data centers')).toBe('Alabama has 109 meetings whose records mention data centers.')
    expect(c.basis).toContain('whose records mention data centers')
    expect(c.basis).toContain('server room or a software contract')
    expect(dataCenterTermMatchCount('data-centers', { meetings: 109 })).toBe(true)
    expect(dataCenterTermMatchCount('guns', { meetings: 109 })).toBe(false)
  })

  it('says the same term-match count when caption facts still hold a narrower map figure', () => {
    const c = pickCaption(
      'data-centers',
      facts({
        meetings: 73,
        reading: 'v4',
        v1_basis: { source: 'meetings whose records mention data centers', meetings: 109, covers: ['speakers'] },
        lean_meetings: 2,
        public_against_meetings: 0,
      }, al),
      al,
    )
    expect(c.kind).toBe('volume')
    expect(captionText(c, 'data centers')).toBe('Alabama has 73 meetings whose records mention data centers.')
  })
})

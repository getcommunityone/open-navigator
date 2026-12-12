import { afterEach, beforeEach, describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { captionSubhead, captionText, pickCaption, positionsMajorityClause, strongVerbNote, withTopicBlank, captionFlags } from './storyCaption'
import { questionPositions, topicPositions } from './topicPositions'

// Test stand-ins: shapes of the caption-facts response (#1200), not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const oh: StoryScope = { stateCode: 'OH', stateName: 'Ohio', city: null }
const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }

function facts(lean: { against: number; for: number; split: number; silent: number } | null, scope: StoryScope = nat, over: Partial<TopicCaptionFacts> = {}): TopicCaptionFacts {
  return {
    topic: 'x',
    topic_id: 1,
    scope: { level: scope.city ? 'city' : scope.stateCode ? 'state' : 'national', state_code: scope.stateCode ?? null, state: scope.stateName, city: scope.city },
    meetings: 700,
    states: [
      // Stand-in populations chosen so California and North Carolina are a near tie by rate (6.6 and 5.9) and Ohio is far behind.
      { state_code: 'CA', state: 'California', meetings: 659, population: 10_000_000 },
      { state_code: 'NC', state: 'North Carolina', meetings: 585, population: 10_000_000 },
      { state_code: 'OH', state: 'Ohio', meetings: 63, population: 11_000_000 },
    ],
    top_state: 'CA',
    ratio_to_next: 1.1,
    place: null,
    places: null,
    speakers: null,
    lean_meetings: lean ? lean.against + lean.for + lean.split + lean.silent : null,
    public_against_meetings: lean ? lean.against : null,
    public_for_meetings: lean ? lean.for : null,
    public_split_meetings: lean ? lean.split : null,
    public_silent_meetings: lean ? lean.silent : null,
    disagreement_meetings: 0,
    disagreement_states: 0,
    ...over,
  }
}
const text = (slug: string, f: TopicCaptionFacts, s: StoryScope, topic: string) => captionText(pickCaption(slug, f, s), topic)


// #2707: the state-gap rule is off on the site; these fall-through tests run with it on.
beforeEach(() => { captionFlags.gap = true })
afterEach(() => { captionFlags.gap = false })

describe('pickCaption (p) position, in the topic words (#1200)', () => {
  it('a state majority states the side in the topic words with the count', () => {
    const c = pickCaption('guns', facts({ against: 10, for: 41, split: 12, silent: 0 }, oh), oh)
    expect(c.kind).toBe('position')
    expect(c.ai).toBe(true)
    expect(captionText(c, 'gun control')).toBe('Ohio mostly favors gun control.')
    expect(c.basis).toMatch(/^Most meetings favored gun limits: 41 of 63 where the public spoke\. /)
    expect(captionText(c, 'gun control')).not.toMatch(/proposal/)
  })

  it('national majority for short-term rentals: wanted limits (topic_lean: against = restricting)', () => {
    const c = pickCaption('short-term-rentals', facts({ against: 304, for: 102, split: 30, silent: 2444 }), nat)
    expect(captionText(c, 'short-term rentals')).toBe(
      'America mostly wants limits on short-term rentals.',
    )
    expect(c.basis).toMatch(/^Most meetings wanted limits on short-term rentals: 304 of 436 where the public spoke\. The public spoke on short-term rentals in 436 of 2,880 meetings read nationwide/)
    // #2965: the public is never "it".
    expect(c.basis).not.toMatch(/ it didn't|on it\./)
    expect(captionSubhead(c, 'short-term-rentals', nat)).toMatch(/read from each meeting's transcript/)
  })

  it('"hates" only for its topics, and only for a majority against', () => {
    expect(text('pickleball', facts({ against: 40, for: 5, split: 5, silent: 0 }), nat, 'pickleball')).toBe(
      'America hates pickleball.',
    )
    // 191 of 206 for (93%): the strong lean the other way (#1711).
    expect(text('pickleball', facts({ against: 5, for: 191, split: 10, silent: 3681 }), nat, 'pickleball')).toBe('America loves pickleball.')
    // 60 of 100 for (60%): a majority, not a strong one, so the topic's own words.
    expect(text('pickleball', facts({ against: 30, for: 60, split: 10, silent: 0 }), nat, 'pickleball')).toMatch(
      /^America mostly wants the pickleball courts\.$/,
    )
    expect(text('water-fluoridation', facts({ against: 40, for: 5, split: 5, silent: 0 }), nat, 'water fluoridation')).not.toMatch(/hates/)
  })

  it('no side with a majority: "is divided on"', () => {
    const c = pickCaption('license-plate-readers', facts({ against: 6, for: 5, split: 2, silent: 30 }, oh), oh)
    expect(c.verdict).toBe('split')
    expect(captionText(c, 'Flock and license plate readers')).toBe(
      'The public in Ohio is divided on Flock and license plate readers.',
    )
    expect(c.basis).toMatch(/^The public was mixed on Flock and license plate readers in the 13 meetings where it spoke\. /)
  })

  it('too few: keeps the count title and says how many meetings have a reading so far', () => {
    const c = pickCaption('guns', facts({ against: 0, for: 1, split: 0, silent: 19 }), nat)
    expect(c.kind).toBe('state_gap')
    expect(captionText(c, 'gun control')).toBe('America’s most talkative states on gun control are California and North Carolina.')
    expect(c.basis).toMatch(/20 of 700 meetings have a reading so far; the public spoke on gun control in 1, too few for a conclusion\.$/)
  })

  it('readings in labels outside the question are said, never counted as a side (#1204)', () => {
    const f = facts({ against: 0, for: 0, split: 0, silent: 413 }, nat, { meetings: 526, lean_meetings: 526 })
    const c = pickCaption('water-fluoridation', f, nat)
    expect(c.kind).not.toBe('position')
    expect(c.basis).toMatch(/413 of 526 meetings have a reading so far; in all of them the public didn't speak on water fluoridation\. 113 meetings more have a reading in labels this page can't show yet\.$/)
  })

  it('no reading at all: says so under the count title', () => {
    const c = pickCaption('guns', facts({ against: 0, for: 0, split: 0, silent: 0 }, oh), oh)
    expect(c.basis).toMatch(/No meeting in Ohio has a reading of the public's position in these counts yet\./)
  })

  it('a city too thin of its own names the broader scope with a conclusion', () => {
    const f = facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, {
      meetings: 2,
      wider: [
        { level: 'state', state_code: 'AL', state: 'Alabama', lean_meetings: 4, public_against_meetings: 1, public_against_states: 1, public_for_meetings: 1, public_split_meetings: 0, public_silent_meetings: 2, disagreement_meetings: 0 },
        { level: 'national', state_code: null, state: null, lean_meetings: 900, public_against_meetings: 300, public_against_states: 30, public_for_meetings: 20, public_split_meetings: 20, public_silent_meetings: 560, disagreement_meetings: 0 },
      ],
    })
    // #1316: the state has too few for a conclusion and the country is never borrowed, so the city keeps its own title.
    const c = pickCaption('data-centers', f, tus)
    expect(c.kind).not.toBe('wider_position')
    expect(captionText(c, 'data centers')).not.toMatch(/^America/)
    // With a state that has a conclusion, the city names its state.
    const alRed = { level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 40, public_against_meetings: 12, public_against_states: 1, public_for_meetings: 1, public_split_meetings: 1, public_silent_meetings: 26, disagreement_meetings: 0 }
    const s = pickCaption('data-centers', facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, { meetings: 2, wider: [alRed] }), tus)
    expect(s.kind).toBe('wider_position')
    expect(s.widerPlace).toBe('Alabama')
    expect(captionText(s, 'data centers')).toBe('Alabama mostly opposes data centers.')
    expect(s.basis).toMatch(/^Tuscaloosa, Alabama talked about data centers in 2 meetings\. Of its 2 meetings read, the public spoke in 1, under the 3 a conclusion of its own needs\. Across Alabama, /)
  })

  const NATIONAL_DC = { level: 'national' as const, state_code: null, state: null, lean_meetings: 900, public_against_meetings: 300, public_against_states: 30, public_for_meetings: 20, public_split_meetings: 20, public_silent_meetings: 560, disagreement_meetings: 0 }

  it('titles are the short conclusion only (#1222, owner 2026-11-26): no counts, no "AI reading", nothing appended', () => {
    const n = pickCaption('data-centers', facts({ against: 283, for: 30, split: 28, silent: 1487 }), nat)
    expect(captionText(n, 'data centers')).toBe('America hates data centers.')
    expect(n.basis).toMatch(/^The public was against data centers in 283 of 341 meetings where it spoke\. /)
    // A place too thin of its own never borrows America's conclusion (#1316): it keeps its own count title.
    const t = pickCaption('data-centers', facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, { meetings: 2, wider: [NATIONAL_DC] }), tus)
    expect(captionText(t, 'data centers')).toBe('Tuscaloosa, Alabama talked about data centers in 2 meetings.')
    const sp = pickCaption('short-term-rentals', facts({ against: 30, for: 30, split: 10, silent: 0 }), nat)
    expect(captionText(sp, 'short-term rentals')).toBe('The public in America is divided on short-term rentals.')
    const ca: StoryScope = { stateCode: 'CA', stateName: 'California', city: null }
    expect(text('short-term-rentals', facts({ against: 30, for: 5, split: 2, silent: 0 }, ca), ca, 'short-term rentals')).toBe('California mostly wants limits on short-term rentals.')
    for (const c of [n, sp]) {
      const title = captionText(c, 'data centers')
      expect(title.length).toBeLessThanOrEqual(60)
      expect(title).not.toMatch(/AI|\d|;|In the United States/)
      expect(c.basis ?? '').not.toMatch(/AI read/)
    }
  })

  it("a place's own counted speakers alone no longer give a stance title (#1711)", () => {
    const f = facts({ against: 1, for: 0, split: 0, silent: 4 }, oh, { speakers: { for: 2, against: 12, question: 0, neutral: 0, states: 1 }, wider: [NATIONAL_DC] })
    const c = pickCaption('data-centers', f, oh)
    // #1711: counted speakers alone no longer earn a stance title, so the place does not get "hates".
    expect(c.kind).not.toBe('sentiment')
    expect(captionText(c, 'data centers')).not.toMatch(/hates|loves/)
  })

  it('p2 never states a zero for a place where the public did not speak', () => {
    // A city whose state has a conclusion (#1316: the broader scope is the state, never the country).
    const cle: StoryScope = { stateCode: 'OH', stateName: 'Ohio', city: 'Cleveland' }
    const ohRed = { ...NATIONAL_DC, level: 'state' as const, state_code: 'OH', state: 'Ohio' }
    const f = facts({ against: 0, for: 0, split: 0, silent: 5 }, cle, { wider: [ohRed, NATIONAL_DC] })
    const c = pickCaption('data-centers', f, cle)
    expect(c.kind).toBe('wider_position')
    expect(c.basis).toMatch(/^Cleveland, Ohio talked about data centers in 700 meetings\. Of its 5 meetings read, the public spoke on it in none\./)
    expect(c.basis).not.toMatch(/\b0 /)
  })

  it('readings in off-list labels are not called "not read yet" in a conclusion basis (#1204)', () => {
    const f = facts({ against: 40, for: 5, split: 5, silent: 100 }, nat, { meetings: 300, lean_meetings: 170 })
    const c = pickCaption('pickleball', f, nat)
    expect(c.basis).toMatch(/20 meetings more have a reading this page can't show yet\. 130 of 300 aren't read yet\./)
  })

  it('a failed reading (null) adds no "no reading yet" claim', () => {
    const f = facts(null, oh)
    expect(pickCaption('guns', f, oh).basis).not.toMatch(/AI reading/)
  })

  it('an older API without split and silent keeps the earlier rules and adds no note', () => {
    const f = facts(null)
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    delete (f as Partial<TopicCaptionFacts>).public_silent_meetings
    const c = pickCaption('guns', f, nat)
    expect(c.kind).toBe('state_gap')
    expect(c.basis).not.toMatch(/AI reading/)
  })
})

const al: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: null }

describe('pickCaption (p) lower tier: the place named from 5 meetings where the public spoke (#1224, owner 2026-11-27)', () => {
  it('a majority below the hates floor names the place with "mostly opposes", never "hates"', () => {
    // 8 meetings where the public spoke (6 against, 2 split): under the state floor of 10 for "hates".
    const c = pickCaption('data-centers', facts({ against: 6, for: 0, split: 2, silent: 63 }, al, { meetings: 71 }), al)
    expect(c.kind).toBe('position')
    expect(c.place).toBe('Alabama')
    expect(captionText(c, 'data centers')).toBe('Alabama mostly opposes data centers.')
    expect(c.basis).toMatch(/^Most meetings were against data centers: 6 of 8 where the public spoke\. /)
  })

  it('a majority for, in the topic words', () => {
    const c = pickCaption('guns', facts({ against: 1, for: 5, split: 1, silent: 40 }, oh), oh)
    expect(captionText(c, 'gun control')).toBe('Ohio mostly favors gun control.')
  })

  it('no majority from 5 meetings is split', () => {
    const c = pickCaption('guns', facts({ against: 2, for: 2, split: 2, silent: 40 }, oh), oh)
    expect(captionText(c, 'gun control')).toBe('The public in Ohio is divided on gun control.')
  })

  it('under 5 meetings where the public spoke keeps the broader fallback (the place is not the title)', () => {
    const c = pickCaption('data-centers', facts({ against: 3, for: 0, split: 1, silent: 60 }, al, { meetings: 64 }), al)
    expect(captionText(c, 'data centers')).not.toMatch(/^Alabama mostly/)
  })

  it('at or over the floor but under 20 meetings, a majority is still "mostly opposes" (#1711)', () => {
    const c = pickCaption('data-centers', facts({ against: 12, for: 1, split: 1, silent: 40 }, al), al)
    expect(captionText(c, 'data centers')).toBe('Alabama mostly opposes data centers.')
  })
})

describe('withTopicBlank (#1224)', () => {
  it('turns the topic phrase in the words into the topic control', () => {
    expect(withTopicBlank([{ blank: 'place' }, ' mostly opposes data centers.'], 'data centers')).toEqual([
      { blank: 'place' },
      ' mostly opposes ',
      { blank: 'topic' },
      '.',
    ])
  })
  it('leads with the topic, never in brackets, when the words do not name it (#1290)', () => {
    expect(withTopicBlank([{ blank: 'place' }, ' mostly favors gun limits.'], 'gun control')).toEqual([
      'On ',
      { blank: 'topic' },
      ': ',
      { blank: 'place' },
      ' mostly favors gun limits.',
    ])
  })
  it('leaves a title that already has the control alone', () => {
    const t = [{ blank: 'place' as const }, ' hates ', { blank: 'topic' as const }, '.']
    expect(withTopicBlank(t, 'data centers')).toBe(t)
  })
})

describe('pickCaption with side=all names both the public and officials (#2085)', () => {
  const clearEncampment = questionPositions(topicPositions('homelessness'), 'Clear homeless encampments from public spaces')

  it('v4 side=all says "where the public or officials took a side" matching the combined 343 count', () => {
    const f = facts({ for: 172, against: 138, split: 33, silent: 8238 }, nat, {
      topic: 'homelessness',
      meetings: 8581,
      reading: 'v4',
      side: 'all',
      proposition: 'p4-clear-encampment',
    })
    const c = pickCaption('homelessness', f, nat, clearEncampment)
    expect(c.kind).toBe('position')
    expect(c.allSides).toBe(true)
    expect(c.basis).toContain('172 of 343 where the public or officials took a side.')
    expect(c.basis).toContain('The public or officials took a side on homelessness in 343 of 8,581 meetings read nationwide')
    expect(c.basis).not.toContain('In 8,238')
    expect(c.basis).not.toContain('where the public spoke')
    expect(c.basis).not.toContain("it didn't speak on it")
    expect(captionSubhead(c, 'homelessness', nat)).toBe(
      "How the public and officials leaned on homelessness at local meetings, read from each meeting's transcript.",
    )
  })

  it('side=public keeps the public wording', () => {
    const pub = facts({ for: 94, against: 138, split: 13, silent: 8336 }, nat, {
      topic: 'homelessness',
      meetings: 8581,
      reading: 'v4',
      side: 'public',
      proposition: 'p4-clear-encampment',
    })
    const cp = pickCaption('homelessness', pub, nat, clearEncampment)
    expect(cp.allSides).toBeUndefined()
    expect(cp.council).toBeUndefined()
    expect(cp.basis).toContain('138 of 245 where the public spoke.')
    expect(cp.basis).not.toMatch(/ it didn't|on it\./)
    expect(captionSubhead(cp, 'homelessness', nat)).toBe(
      "How the public leaned on homelessness at local meetings, read from each meeting's transcript.",
    )
  })

  it('side=council names voting officials, never "the public" (#2103)', () => {
    const council = facts({ for: 94, against: 138, split: 13, silent: 8336 }, nat, {
      topic: 'homelessness',
      meetings: 8581,
      reading: 'v4',
      side: 'council',
      proposition: 'p4-clear-encampment',
    })
    const c = pickCaption('homelessness', council, nat, clearEncampment)
    expect(c.kind).toBe('position')
    expect(c.council).toBe(true)
    expect(c.allSides).toBeUndefined()
    expect(c.basis).toContain('138 of 245 where voting officials took a side.')
    expect(c.basis).toContain('Voting officials took a side on homelessness in 245 of 8,581 meetings read nationwide')
    expect(c.basis).not.toContain('In 8,336')
    expect(c.basis).not.toMatch(/the public|it didn't speak/)
    expect(captionSubhead(c, 'homelessness', nat)).toBe(
      "How voting officials leaned on homelessness at local meetings, read from each meeting's transcript.",
    )
  })

  it('side=council sentiment and wider subheads, and the strong-verb note, name voting officials (#2103)', () => {
    expect(captionSubhead({ kind: 'sentiment', template: [], place: 'x', basis: null, ai: true, council: true }, 'data-centers', nat)).toBe(
      'At local meetings across the country, voting officials have mostly spoken against data centers.',
    )
    expect(captionSubhead({ kind: 'wider_position', template: [], place: 'x', basis: null, ai: true, council: true, widerPlace: 'Ohio' }, 'data-centers', oh)).toMatch(
      /enough meetings where voting officials took a side on data centers to call\. Showing Ohio\.$/,
    )
    expect(strongVerbNote('data-centers', 'council')).toContain('only when voting officials took a side in at least 20 meetings')
    expect(strongVerbNote('data-centers', 'all')).toContain('only when the public or officials took a side in at least 20 meetings')
    expect(strongVerbNote('data-centers')).toContain('only when the public spoke in at least 20 meetings')
    expect(positionsMajorityClause('mostly opposed it', 'data centers', 'council')).toBe('voting officials mostly opposed data centers')
  })

  it('v1 reading with side=all keeps public-only wording because v1 ignores side', () => {
    const f = facts({ against: 304, for: 102, split: 30, silent: 2444 }, nat, {
      topic: 'short-term-rentals',
      reading: 'v1',
      side: 'all',
    })
    const c = pickCaption('short-term-rentals', f, nat)
    expect(c.allSides).toBeUndefined()
    expect(c.basis).toMatch(/^Most meetings wanted limits on short-term rentals: 304 of 436 where the public spoke\. /)
  })

  it('v4 side=all updates split, generic, wider_position, and readingSoFar wording consistently', () => {
    const splitC = pickCaption(
      'license-plate-readers',
      facts({ against: 6, for: 5, split: 2, silent: 30 }, oh, { reading: 'v4', side: 'all' }),
      oh,
    )
    expect(splitC.basis).toMatch(/^The public and officials were mixed on Flock and license plate readers in the 13 meetings where either took a side\. /)
    expect(splitC.basis).toMatch(/The public or officials took a side on .+ in 13 of 43 meetings read /)

    const thinC = pickCaption(
      'guns',
      facts({ against: 0, for: 1, split: 0, silent: 19 }, nat, { reading: 'v4', side: 'all' }),
      nat,
    )
    expect(thinC.basis).toMatch(/the public or officials took a side on gun control in 1, too few for a conclusion\.$/)

    const alRed = { level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 40, public_against_meetings: 12, public_against_states: 1, public_for_meetings: 1, public_split_meetings: 1, public_silent_meetings: 26, disagreement_meetings: 0 }
    const widerC = pickCaption(
      'data-centers',
      facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, { meetings: 2, reading: 'v4', side: 'all', wider: [alRed] }),
      tus,
    )
    expect(widerC.kind).toBe('wider_position')
    expect(widerC.allSides).toBe(true)
    expect(widerC.basis).toContain('Of its 2 meetings read, the public or officials took a side in 1, under the 3 a conclusion of its own needs.')
    expect(widerC.basis).toContain('Across Alabama, the public or officials were against data centers in 12 of 14 meetings where either took a side.')
    expect(captionSubhead(widerC, 'data-centers', tus)).toBe(
      "Tuscaloosa, Alabama hasn't had enough meetings where the public or officials took a side on data centers to call. Showing Alabama.",
    )
  })

  it('v4 side=all with GENERIC_POSITIONS omits "public mostly" from the basis parenthetical', () => {
    const f = facts({ for: 172, against: 138, split: 33, silent: 8238 }, nat, {
      topic: 'homelessness',
      meetings: 8581,
      reading: 'v4',
      side: 'all',
    })
    // Calling without questionPositions exercises GENERIC_POSITIONS (as HomeTopicStoryCard does).
    const c = pickCaption('homelessness', f, nat)
    expect(c.kind).toBe('position')
    expect(c.basis).toContain('The public or officials mostly supported homelessness in 172 of 343 meetings where either took a side.')
    expect(c.basis).toContain('The public or officials took a side on homelessness in 343 of 8,581 meetings read nationwide: 172 for, 138 against and 33 split.')
    expect(c.basis).not.toMatch(/public mostly/i)
  })

  it('v4 side=all updates insufficient (readingLine) and legacy sentiment wording', () => {
    // Data centers with <5 speakers and <3 tallied decisions triggers checkAgainstRecord -> readingLine.
    const ins = pickCaption(
      'data-centers',
      facts({ against: 40, for: 5, split: 5, silent: 20 }, nat, {
        topic: 'data-centers',
        meetings: 70,
        reading: 'v4',
        side: 'all',
        speakers: { for: 0, against: 2, question: 0, neutral: 0, states: 1, meetings_reviewed: 2 },
        votes: { decisions: 1, for: 5, against: 0 },
      }),
      nat,
    )
    expect(ins.kind).toBe('insufficient')
    expect(ins.basis).toContain('found the public or officials taking a side on data centers in 50')
    expect(ins.basis).not.toContain('found the public speaking')

    // Older payload without public_split_meetings falls through to legacy (a) sentiment.
    const legacyFacts = facts(null, oh, {
      topic: 'short-term-rentals',
      lean_meetings: 20,
      public_against_meetings: 15,
      reading: 'v4',
      side: 'all',
    })
    delete (legacyFacts as Partial<TopicCaptionFacts>).public_split_meetings
    delete (legacyFacts as Partial<TopicCaptionFacts>).public_silent_meetings
    const sent = pickCaption('short-term-rentals', legacyFacts, oh)
    expect(sent.kind).toBe('sentiment')
    expect(sent.allSides).toBe(true)
    expect(sent.basis).toContain('the public or officials mostly opposed short-term rentals.')
    expect(captionSubhead(sent, 'short-term-rentals', oh)).toBe(
      'At local meetings in Ohio, the public or officials have mostly spoken against short-term rentals.',
    )
  })

  it('positionsMajorityClause uses plural "were" under allSides and keeps singular "was" for public', () => {
    expect(positionsMajorityClause('were against plans to clear encampments', 'homelessness', true)).toBe(
      'the public and officials were mostly against plans to clear encampments',
    )
    expect(positionsMajorityClause('favored plans to clear encampments', 'homelessness', true)).toBe(
      'the public and officials mostly favored plans to clear encampments',
    )
    expect(positionsMajorityClause('mostly opposed it', 'data centers', true)).toBe(
      'the public and officials mostly opposed data centers',
    )
    expect(positionsMajorityClause('were against the courts', 'pickleball', false)).toBe(
      'the public mostly was against the courts',
    )
    expect(positionsMajorityClause('mostly opposed it', 'data centers', false)).toBe(
      'the public mostly opposed data centers',
    )
  })
})

describe('a split title names the chosen question (#2133)', () => {
  const site = questionPositions(topicPositions('homelessness'), 'approve the proposed location for a homeless shelter')
  it('reads "on [topic] is divided over plans to <question>"', () => {
    const f = facts({ for: 41, against: 40, split: 12, silent: 1929 }, nat, {
      topic: 'homelessness',
      meetings: 2022,
      reading: 'v4',
      side: 'public',
      proposition: 'p5-site',
    })
    const c = pickCaption('homelessness', f, nat, site)
    const text = c.template.map((p) => (typeof p === 'string' ? p : `[${p.blank}]`)).join('')
    expect(text).toBe('The public in [place] on [topic] is divided over plans to approve the proposed location for a homeless shelter.')
  })
  it('the counts say for/against once, not the whole question again (#2123)', () => {
    const f = facts({ for: 41, against: 40, split: 12, silent: 1929 }, nat, { topic: 'homelessness', meetings: 2022, reading: 'v4', side: 'public' })
    const c = pickCaption('homelessness', f, nat, site)
    expect(c.basis).toContain(': 41 for, 40 against and 12 split.')
  })
})

describe('a homelessness stance title names the action, not the topic (#2134)', () => {
  const words = topicPositions('homelessness-and-shelters')
  const render = (p: ReturnType<typeof pickCaption>) => p.template.map((x) => (typeof x === 'string' ? x : x.blank === 'place' ? 'America' : '[topic]')).join('')
  it('"for" reads "America’s meetings mostly backed adding shelter and services."', () => {
    const f = facts({ for: 60, against: 10, split: 5, silent: 100 }, nat, { topic: 'homelessness-and-shelters', reading: 'v4', side: 'public' })
    expect(render(pickCaption('homelessness-and-shelters', f, nat, words))).toBe('America’s meetings mostly backed adding shelter and services.')
  })
  it('keeps a correct title like "mostly opposes data centers"', () => {
    const f = facts({ for: 10, against: 20, split: 5, silent: 100 }, nat, { topic: 'data-centers', reading: 'v4', side: 'public' })
    expect(render(pickCaption('data-centers', f, nat, topicPositions('data-centers')))).toContain('mostly opposes [topic]')
  })
})

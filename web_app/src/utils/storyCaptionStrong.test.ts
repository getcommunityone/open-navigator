import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { CAPTION_COPY, STRONG_MIN_MEETINGS, STRONG_MIN_SHARE, captionText, isStrongLean, pickCaption, strongVerbNote } from './storyCaption'

// "hates" / "loves" only for a strong lean (#1711, owner 2026-12-03). Test stand-ins, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const tx: StoryScope = { stateCode: 'TX', stateName: 'Texas', city: null }
const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }

function facts(lean: { against: number; for: number; split: number; silent: number }, scope: StoryScope = nat, over: Partial<TopicCaptionFacts> = {}): TopicCaptionFacts {
  return {
    topic: 'x',
    topic_id: 1,
    scope: { level: scope.city ? 'city' : scope.stateCode ? 'state' : 'national', state_code: scope.stateCode ?? null, state: scope.stateName, city: scope.city },
    meetings: 700,
    states: [],
    top_state: null,
    ratio_to_next: null,
    place: null,
    places: null,
    speakers: null,
    lean_meetings: lean.against + lean.for + lean.split + lean.silent,
    public_against_meetings: lean.against,
    public_for_meetings: lean.for,
    public_split_meetings: lean.split,
    public_silent_meetings: lean.silent,
    disagreement_meetings: 0,
    disagreement_states: 0,
    ...over,
  } as TopicCaptionFacts
}
const title = (slug: string, f: TopicCaptionFacts, s: StoryScope) => captionText(pickCaption(slug, f, s), CAPTION_COPY[slug].topic)

const maj = (count: number, of: number) => ({ kind: 'majority' as const, side: 'against' as const, count, of })

describe('isStrongLean (#1711)', () => {
  it('names its numbers', () => {
    expect(STRONG_MIN_MEETINGS).toBe(20)
    expect(STRONG_MIN_SHARE).toBe(0.7)
  })
  it('14 of 20 (70%) is strong; 13 of 20 (65%) is not', () => {
    expect(isStrongLean(maj(14, 20))).toBe(true)
    expect(isStrongLean(maj(13, 20))).toBe(false)
  })
  it('19 of 19 is under 20 meetings; 20 of 20 is strong', () => {
    expect(isStrongLean(maj(19, 19))).toBe(false)
    expect(isStrongLean(maj(20, 20))).toBe(true)
  })
  it('a split verdict is never strong', () => {
    expect(isStrongLean({ kind: 'split', of: 40 })).toBe(false)
  })
})

describe('"hates" and "loves" at state scope (#1711)', () => {
  it('17 against of 18 (Texas, #1689): under 20 meetings, "mostly opposes"', () => {
    expect(title('data-centers', facts({ against: 17, for: 0, split: 1, silent: 50 }, tx), tx)).toBe('Texas mostly opposes data centers.')
  })
  it('16 against of 20: "hates"', () => {
    expect(title('data-centers', facts({ against: 16, for: 2, split: 2, silent: 50 }, tx), tx)).toBe('Texas hates data centers.')
  })
  it('13 against of 20: "mostly opposes"', () => {
    expect(title('data-centers', facts({ against: 13, for: 4, split: 3, silent: 50 }, tx), tx)).toBe('Texas mostly opposes data centers.')
  })
  it('16 for of 20: "loves"', () => {
    expect(title('data-centers', facts({ against: 2, for: 16, split: 2, silent: 50 }, tx), tx)).toBe('Texas loves data centers.')
  })
  it('12 for of 20: the plain for-side words', () => {
    const t = title('data-centers', facts({ against: 4, for: 12, split: 4, silent: 50 }, tx), tx)
    expect(t).not.toMatch(/loves|hates/)
    expect(t).toMatch(/^Texas /)
  })
})

describe('national and broader scope (#1711)', () => {
  it('283 against, 14 for, 44 split (341 spoke): unchanged "America hates data centers."', () => {
    expect(title('data-centers', facts({ against: 283, for: 14, split: 44, silent: 1487 }), nat)).toBe('America hates data centers.')
  })
  it('a thin city shows the state headline on the state\'s own counts: strong "hates", weak "mostly opposes"', () => {
    const wider = (against: number, forN: number) => ({ level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 100, public_against_meetings: against, public_against_states: 1, public_for_meetings: forN, public_split_meetings: 1, public_silent_meetings: 50, disagreement_meetings: 0 })
    const thin = (w: ReturnType<typeof wider>) => facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, { meetings: 2, wider: [w] })
    expect(title('data-centers', thin(wider(30, 2)), tus)).toBe('Alabama hates data centers.')
    expect(title('data-centers', thin(wider(12, 2)), tus)).toBe('Alabama mostly opposes data centers.')
  })
})

describe('legacy rules never say "hates" (#1711)', () => {
  it('(a): a count of public-against meetings has no share, so the plain sentence', () => {
    const f = facts({ against: 0, for: 0, split: 0, silent: 0 }, nat, { lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32 })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    const c = pickCaption('data-centers', f, nat)
    expect(c.kind).toBe('sentiment')
    expect(captionText(c, 'data centers')).toBe('America mostly opposes data centers.')
  })
  it('(a2): a broader scope\'s count with no share reads the plain sentence', () => {
    const w = { level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 71, public_against_meetings: 12, public_against_states: 1, disagreement_meetings: 0 }
    const f = facts({ against: 0, for: 0, split: 0, silent: 0 }, tus, { meetings: 2, public_against_meetings: 0, wider: [w] })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    const c = pickCaption('data-centers', f, tus)
    expect(c.kind).toBe('wider_sentiment')
    expect(captionText(c, 'data centers')).toBe('Alabama mostly opposes data centers.')
  })
  it('counted speakers alone give no stance title', () => {
    const f = facts({ against: 0, for: 0, split: 0, silent: 0 }, tx, { meetings: 30, speakers: { for: 0, against: 40, question: 0, neutral: 0, states: 1 } })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    const c = pickCaption('data-centers', f, tx)
    expect(c.kind).not.toBe('sentiment')
    expect(captionText(c, 'data centers')).not.toMatch(/hates|loves/)
  })
})

describe('strongVerbNote (#1711)', () => {
  it('states the rule from the constants for a topic with the verbs; null otherwise', () => {
    expect(strongVerbNote('data-centers')).toBe(
      'The title says "hates" or "loves" only when the public spoke in at least 20 meetings and at least 70% of them leaned that way. A smaller majority reads "mostly opposes" or "mostly supports".',
    )
    expect(strongVerbNote('water-fluoridation')).toBeNull()
    expect(strongVerbNote(undefined)).toBeNull()
  })
  it('loves is set on exactly the topics with hates', () => {
    for (const [k, c] of Object.entries(CAPTION_COPY)) expect(Boolean(c.loves), k).toBe(Boolean(c.hates))
  })
})

// Review of #1713: the lower tier (5 to 49 meetings nationally) dropped "hates" but kept "loves", so the country could
// read "loves" on 20 meetings, under the national floor of 50.
describe('the national floor of 50 holds for both strong verbs (#1711)', () => {
  it('never says "loves" nationally under 50 meetings where the public spoke, however lopsided', () => {
    const t = title('data-centers', facts({ against: 3, for: 14, split: 3, silent: 100 }), nat)
    expect(t).not.toMatch(/loves/)
    expect(t).not.toMatch(/hates/)
  })
  it('never says "hates" nationally under 50 meetings where the public spoke', () => {
    const t = title('data-centers', facts({ against: 40, for: 2, split: 3, silent: 100 }), nat)
    expect(t).not.toMatch(/hates/)
    expect(t).toMatch(/mostly opposes/)
  })
  it('says "loves" nationally from 50 meetings with 70% for', () => {
    expect(title('data-centers', facts({ against: 5, for: 40, split: 5, silent: 100 }), nat)).toMatch(/loves/)
  })
})

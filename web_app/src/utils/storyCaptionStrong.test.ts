import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { CAPTION_COPY, STRONG_MIN_MEETINGS, STRONG_MIN_SHARE, captionSubhead, captionText, isStrongLean, pickCaption, strongVerbNote } from './storyCaption'
import { recordedEvidence, voteMajoritySide, voteSide } from './stanceEvidence'
import { questionPositions, topicPositions } from './topicPositions'

// "hates" / "loves" only for a strong lean (#1711, owner 2026-12-03). Test stand-ins, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const tx: StoryScope = { stateCode: 'TX', stateName: 'Texas', city: null }
const al: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: null }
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
    expect(title('data-centers', facts({ against: 17, for: 0, split: 1, silent: 50 }, tx), tx)).toBe('The public in Texas mostly opposes data centers.')
  })
  it('16 against of 20: "hates"', () => {
    expect(title('data-centers', facts({ against: 16, for: 2, split: 2, silent: 50 }, tx), tx)).toBe('The public in Texas hates data centers.')
  })
  it('13 against of 20: "mostly opposes"', () => {
    expect(title('data-centers', facts({ against: 13, for: 4, split: 3, silent: 50 }, tx), tx)).toBe('The public in Texas mostly opposes data centers.')
  })
  it('16 for of 20: "loves"', () => {
    expect(title('data-centers', facts({ against: 2, for: 16, split: 2, silent: 50 }, tx), tx)).toBe('The public in Texas loves data centers.')
  })
  it('12 for of 20: the plain for-side words', () => {
    const t = title('data-centers', facts({ against: 4, for: 12, split: 4, silent: 50 }, tx), tx)
    expect(t).not.toMatch(/loves|hates/)
    expect(t).toMatch(/^The public in Texas /)
  })
})

describe('national and broader scope (#1711)', () => {
  it('283 against, 14 for, 44 split (341 spoke): unchanged "America’s public hates data centers."', () => {
    expect(title('data-centers', facts({ against: 283, for: 14, split: 44, silent: 1487 }), nat)).toBe('America’s public hates data centers.')
  })
  // #1807: a broader scope's recorded votes come with it, so the town shows exactly the title the state's page shows.
  const wider = (against: number, forN: number, votes?: { decisions_for: number; decisions_against: number } | null) => ({
    level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 100, public_against_meetings: against, public_against_states: 1,
    public_for_meetings: forN, public_split_meetings: 1, public_silent_meetings: 50, disagreement_meetings: 0,
    ...(votes === undefined ? {} : { votes: votes ? { decisions: votes.decisions_for + votes.decisions_against, for: 0, against: 0, ...votes } : null }),
  })
  const thin = (w: ReturnType<typeof wider>) => facts({ against: 0, for: 1, split: 0, silent: 1 }, tus, { meetings: 2, wider: [w] })
  it('a thin city and its state with the same facts show the same title (#1807)', () => {
    const stateLean = { against: 30, for: 2, split: 1, silent: 50 }
    for (const v of [null, { decisions_for: 0, decisions_against: 4 }, { decisions_for: 3, decisions_against: 2 }, { decisions_for: 1, decisions_against: 4 }]) {
      const votes = v ? { votes: { decisions: v.decisions_for + v.decisions_against, for: 0, against: 0, ...v } } : {}
      const own = title('data-centers', facts(stateLean, al, { meetings: 100, ...votes }), al)
      const town = title('data-centers', thin(wider(30, 2, v)), tus)
      expect(town).toBe(own)
    }
  })
  it('the town shows the strong verb when the state\'s votes do not point the other way', () => {
    expect(title('data-centers', thin(wider(30, 2, { decisions_for: 0, decisions_against: 4 })), tus)).toBe('The public in Alabama hates data centers.')
  })
  it('the town shows "is divided on" when most of the state\'s decisions went the other way, with the state\'s votes in the basis', () => {
    const c = pickCaption('data-centers', thin(wider(30, 2, { decisions_for: 3, decisions_against: 2 })), tus)
    expect(captionText(c, 'data centers')).toBe('In Alabama, the public and the recorded votes are divided on data centers.')
    expect(c.kind).toBe('wider_position')
    expect(c.basis).toMatch(/Recorded votes went the other way: 3 of 5 decisions with a recorded vote went for data centers\.$/)
  })
  it('a smaller majority stays "mostly opposes", and without the state\'s votes (older server) there is no strong verb', () => {
    expect(title('data-centers', thin(wider(12, 2, { decisions_for: 0, decisions_against: 4 })), tus)).toBe('The public in Alabama mostly opposes data centers.')
    expect(title('data-centers', thin(wider(30, 2)), tus)).toBe('The public in Alabama mostly opposes data centers.')
  })
})

describe('legacy rules never say "hates" (#1711)', () => {
  it('(a): a count of public-against meetings has no share, so the plain sentence', () => {
    const f = facts({ against: 0, for: 0, split: 0, silent: 0 }, nat, { lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32 })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    const c = pickCaption('data-centers', f, nat)
    expect(c.kind).toBe('sentiment')
    expect(captionText(c, 'data centers')).toBe('America’s public mostly opposes data centers.')
  })
  it('(a2): a broader scope\'s count with no share reads the plain sentence', () => {
    const w = { level: 'state' as const, state_code: 'AL', state: 'Alabama', lean_meetings: 71, public_against_meetings: 12, public_against_states: 1, disagreement_meetings: 0 }
    const f = facts({ against: 0, for: 0, split: 0, silent: 0 }, tus, { meetings: 2, public_against_meetings: 0, wider: [w] })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings
    const c = pickCaption('data-centers', f, tus)
    expect(c.kind).toBe('wider_sentiment')
    expect(captionText(c, 'data centers')).toBe('The public in Alabama mostly opposes data centers.')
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
      `The title says "hates" or "loves" only when the public spoke in at least 20 meetings, at least 70% of them leaned that way, and no more recorded decisions went the other way than went that way. A smaller majority reads "mostly opposes" or "mostly supports". Where more recorded decisions went the other way, the title says the public and the recorded votes are divided. Where officials sided against the public at volume, it says the public and officials are divided. A title that states one side says whose view it is: the public's, the voting officials', or both together, as chosen under Compare.`,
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

// One rule for every level (#1781, owner 2026-12-04: "we should not use hate at the national level if it is not true use the
// nuance of the state level"). A strong verb is for a record with nothing pointing the other way: when most of the scope's
// decisions with a recorded vote went the other way, the title is "is divided on", for the nation as for a state.
describe('a strong verb gives way when most recorded votes went the other way (#1781)', () => {
  const votes = (decisions_for: number, decisions_against: number) => ({
    votes: { decisions: decisions_for + decisions_against, for: 0, against: 0, decisions_for, decisions_against },
  })
  const nation = { against: 283, for: 14, split: 44, silent: 1487 }

  it('voteMajoritySide: more than half, where voteSide needs two thirds', () => {
    const e = (f: number, a: number) => recordedEvidence(facts(nation, nat, votes(f, a)))
    expect(voteSide(e(7, 5))).toBeNull()
    expect(voteMajoritySide(e(7, 5))).toBe('for')
    expect(voteMajoritySide(e(5, 7))).toBe('against')
    expect(voteMajoritySide(e(6, 6))).toBeNull()
    expect(voteMajoritySide(recordedEvidence(facts(nation, nat)))).toBeNull()
  })

  it('the nation: 283 of 341 against, 7 of 12 decisions for: "America is divided on data centers."', () => {
    const c = pickCaption('data-centers', facts(nation, nat, votes(7, 5)), nat)
    expect(captionText(c, 'data centers')).toBe('In America, the public and the recorded votes are divided on data centers.')
    expect(c.kind).toBe('disagreement')
    expect(c.basis).toContain('The public was against data centers in 283 of 341 meetings where it spoke.')
    expect(c.basis).toMatch(/Recorded votes went the other way: 7 of 12 decisions with a recorded vote went for data centers\.$/)
  })

  it('the nation: votes that went with the public leave "hates"', () => {
    expect(title('data-centers', facts(nation, nat, votes(5, 7)), nat)).toBe('America’s public hates data centers.')
  })

  it('the nation: an even split of decisions leaves "hates"', () => {
    expect(title('data-centers', facts(nation, nat, votes(6, 6)), nat)).toBe('America’s public hates data centers.')
  })

  it('a state: 16 of 20 against, 3 of 5 decisions for: "Texas is divided on data centers."', () => {
    expect(title('data-centers', facts({ against: 16, for: 2, split: 2, silent: 50 }, tx, votes(3, 2)), tx)).toBe('In Texas, the public and the recorded votes are divided on data centers.')
  })

  it('"loves" gives way the same way: 16 of 20 for, 3 of 5 decisions against', () => {
    expect(title('data-centers', facts({ against: 2, for: 16, split: 2, silent: 50 }, tx, votes(2, 3)), tx)).toBe('In Texas, the public and the recorded votes are divided on data centers.')
  })

  it('a title without a strong verb still needs two thirds of the decisions (#1290)', () => {
    // 13 of 20 against is "mostly opposes"; 3 of 5 decisions for is under two thirds, so the title stands.
    expect(title('data-centers', facts({ against: 13, for: 4, split: 3, silent: 50 }, tx, votes(3, 2)), tx)).toBe('The public in Texas mostly opposes data centers.')
    // 4 of 5 is over two thirds: divided, as before.
    expect(title('data-centers', facts({ against: 13, for: 4, split: 3, silent: 50 }, tx, votes(4, 1)), tx)).toBe('In Texas, the public and the recorded votes are divided on data centers.')
  })

  it('the "fever pitch" line stands only under a title that says "hates"', () => {
    const hates = pickCaption('data-centers', facts(nation, nat, votes(5, 7)), nat)
    expect(captionSubhead(hates, 'data-centers', nat)).toContain('fever pitch')
    const divided = pickCaption('data-centers', facts(nation, nat, votes(7, 5)), nat)
    expect(captionSubhead(divided, 'data-centers', nat)).not.toContain('fever pitch')
    // The older rule (a), for a server that sends no split: its title is "mostly opposes", so no "fever pitch" either.
    const legacy = facts({ against: 0, for: 0, split: 0, silent: 0 }, nat, { lean_meetings: 1828, public_against_meetings: 283, public_against_states: 32 })
    delete (legacy as Partial<TopicCaptionFacts>).public_split_meetings
    const older = pickCaption('data-centers', legacy, nat)
    expect(older.kind).toBe('sentiment')
    expect(captionText(older, 'data centers')).toBe('America’s public mostly opposes data centers.')
    expect(captionSubhead(older, 'data-centers', nat)).not.toContain('fever pitch')
    // A national majority under 70% reads "mostly opposes": no "fever pitch" there either.
    const mostly = pickCaption('data-centers', facts({ against: 60, for: 25, split: 15, silent: 400 }, nat), nat)
    expect(captionText(mostly, 'data centers')).toBe('America’s public mostly opposes data centers.')
    expect(captionSubhead(mostly, 'data-centers', nat)).not.toContain('fever pitch')
  })
})

describe('a chosen question brings its own words (#2080)', () => {
  const q = questionPositions(topicPositions('data-centers'), 'approve the proposed location for a data center')
  it('names the question, never the topic-wide strong verb', () => {
    const f = facts({ against: 16, for: 2, split: 2, silent: 50 }, tx)
    expect(title('data-centers', f, tx)).toBe('The public in Texas hates data centers.')
    const chosen = captionText(pickCaption('data-centers', f, tx, q), CAPTION_COPY['data-centers'].topic)
    expect(chosen).toBe('On data centers, the public in Texas mostly opposes plans to approve the proposed location for a data center.')
    expect(chosen).not.toMatch(/hates|loves/)
  })
  it('for and against in the words say which action', () => {
    expect(q.for).toBe('For: approve the proposed location for a data center')
    expect(q.against).toBe('Against: approve the proposed location for a data center')
    expect(q.forVerb).toBe('wanted to approve the proposed location for a data center')
  })
})

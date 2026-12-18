import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { CAPTION_COPY, LEAN_MIN_READ_SHARE, LEAN_MIN_SHARE, captionText, leanPasses, pickCaption } from './storyCaption'
import { questionPositions, topicPositions } from './topicPositions'

// #4419 (owner, 2026-12-17): no "hates" / "loves"; a lean title only past two gates. Test stand-ins, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const tx: StoryScope = { stateCode: 'TX', stateName: 'Texas', city: null }
const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }

function facts(
  lean: { against: number; for: number; split: number; silent: number },
  scope: StoryScope = nat,
  over: Partial<TopicCaptionFacts> = {},
): TopicCaptionFacts {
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
const title = (slug: string, f: TopicCaptionFacts, s: StoryScope) => captionText(pickCaption(slug, f, s), CAPTION_COPY[slug]?.topic ?? slug.replace(/-/g, ' '))
const maj = (count: number, of: number) => ({ kind: 'majority' as const, side: 'against' as const, count, of })

describe('the lean gates (#4419)', () => {
  it('names its numbers', () => {
    expect(LEAN_MIN_READ_SHARE).toBe(0.5)
    expect(LEAN_MIN_SHARE).toBe(0.6)
  })
  it('read share: 350 of 700 passes, 349 of 700 does not', () => {
    expect(leanPasses({ meetings: 700, read: 350 }, maj(10, 10))).toBe(true)
    expect(leanPasses({ meetings: 700, read: 349 }, maj(10, 10))).toBe(false)
  })
  it('lean share: 6 of 10 passes, 59 of 100 does not', () => {
    expect(leanPasses({ meetings: 10, read: 10 }, maj(6, 10))).toBe(true)
    expect(leanPasses({ meetings: 100, read: 100 }, maj(59, 100))).toBe(false)
  })
  it('a scope without a total or a read count fails, and a split never leans', () => {
    expect(leanPasses({ meetings: null, read: 10 }, maj(10, 10))).toBe(false)
    expect(leanPasses({ meetings: 10, read: 0 }, maj(10, 10))).toBe(false)
    expect(leanPasses({ meetings: 10, read: 10 }, { kind: 'split', of: 10 })).toBe(false)
  })
})

describe('lean, split and neutral titles (#4419)', () => {
  it('a lean passes both gates: "In most meetings we\'ve read in …"', () => {
    const f = facts({ against: 250, for: 47, split: 44, silent: 200 })
    expect(title('data-centers', f, nat)).toBe("In most meetings we've read in America, residents who spoke were against data centers.")
    expect(title('data-centers', facts({ against: 4, for: 30, split: 2, silent: 400 }, tx), tx)).toBe(
      "In most meetings we've read in Texas, residents who spoke were for data centers.",
    )
  })
  it('traffic safety never reads "wanted traffic safety"', () => {
    const f = facts({ against: 2, for: 10, split: 0, silent: 300 }, tx, { meetings: 400 })
    const t = title('traffic-safety', f, tx)
    expect(t).toBe("In most meetings we've read in Texas, residents who spoke on traffic safety wanted traffic slowed.")
  })
  it('a split reads divided, with no gate beyond its floor', () => {
    const f = facts({ against: 15, for: 15, split: 10, silent: 100 })
    expect(title('data-centers', f, nat)).toBe("In meetings we've read in America, residents who spoke were divided on data centers.")
  })
  it('a chosen question keeps its own words in the same voice (#2133)', () => {
    const words = questionPositions(topicPositions('homelessness-and-shelters'), 'clear or close a specific encampment')
    const f = facts({ against: 3, for: 20, split: 1, silent: 300 }, tus, { meetings: 400 })
    const t = captionText(pickCaption('homelessness-and-shelters', f, tus, words), 'shelters')
    expect(t).toBe("In most meetings we've read in Tuscaloosa, Alabama, residents who spoke on shelters wanted to clear or close a specific encampment.")
  })
  it('read share under half: the title takes no side and the basis keeps the real counts', () => {
    const f = facts({ against: 98, for: 60, split: 29, silent: 100 }, nat, { meetings: 1000, lean_meetings: 287 })
    const c = pickCaption('data-centers', f, nat)
    expect(c.kind).toBe('neutral')
    expect(captionText(c, 'data centers')).toBe('What residents said about data centers in America.')
    expect(c.basis).toContain("We've read 287 of 1,000 meetings on data centers.")
    expect(c.basis).toContain('Residents spoke on it in 187; in 98 of those, most were against data centers.')
  })
  it('lean share under 60%: neutral, even when most of the meetings are read', () => {
    const f = facts({ against: 55, for: 35, split: 10, silent: 500 }, nat, { meetings: 700 })
    expect(pickCaption('data-centers', f, nat).kind).toBe('neutral')
  })
  it('no total on the scope: it fails the gate, nothing is guessed', () => {
    const f = facts({ against: 90, for: 5, split: 5, silent: 500 }, nat, { meetings: null as unknown as number })
    expect(pickCaption('data-centers', f, nat).kind).toBe('neutral')
  })
  it('a neutral basis states no zero', () => {
    const f = facts({ against: 6, for: 0, split: 0, silent: 100 }, tx, { meetings: 1000 })
    const c = pickCaption('data-centers', f, tx)
    expect(c.basis).not.toMatch(/\b0 /)
  })
  it('no title or basis carries a template placeholder or a strong verb', () => {
    for (const slug of Object.keys(CAPTION_COPY)) {
      for (const f of [facts({ against: 80, for: 5, split: 5, silent: 20 }), facts({ against: 5, for: 80, split: 5, silent: 20 }), facts({ against: 10, for: 10, split: 10, silent: 2000 })]) {
        const c = pickCaption(slug, f, nat)
        const text = `${captionText(c, CAPTION_COPY[slug].topic)} ${c.basis ?? ''}`
        expect(text).not.toMatch(/\[(place|topic)\]|\bhates?\b|\bloves?\b|mostly (wants|opposes|supports)/i)
      }
    }
  })
})

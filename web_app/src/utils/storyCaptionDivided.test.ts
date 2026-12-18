// #2135: a "divided" title names who is divided; a one-sided title names whose view it is when Compare is not the public.
// Test stand-ins: shapes of the caption-facts response, not warehouse figures.
import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { captionText, pickCaption } from './storyCaption'

const nat: StoryScope = { stateName: null, city: null }
const tx: StoryScope = { stateCode: 'TX', stateName: 'Texas', city: null }
const tus: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: 'Tuscaloosa' }
const SCOPES: Array<[string, StoryScope, string]> = [
  ['nation', nat, 'America'],
  ['a state', tx, 'Texas'],
  ['a city', tus, 'Tuscaloosa, Alabama'],
]

function facts(lean: { against: number; for: number; split: number; silent: number }, scope: StoryScope, over: Partial<TopicCaptionFacts> = {}): TopicCaptionFacts {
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
const votes = (decisions_for: number, decisions_against: number) => ({
  votes: { decisions: decisions_for + decisions_against, for: 0, against: 0, decisions_for, decisions_against },
})
const text = (slug: string, f: TopicCaptionFacts, s: StoryScope, topic: string) => captionText(pickCaption(slug, f, s), topic)

describe.each(SCOPES)('divided and one-sided titles name the group, for %s', (_n, scope, place) => {
  it('officials against the public: "[Place]’s public and officials are divided on [topic]."', () => {
    const f = facts({ against: 40, for: 0, split: 0, silent: 100 }, scope, { disagreement_meetings: 30, disagreement_states: 5 })
    delete (f as Partial<TopicCaptionFacts>).public_split_meetings // an older server sends no position counts
    expect(text('guns', f, scope, 'guns')).toBe(`${place}’s public and officials are divided on guns.`)
  })

  it('the public against the recorded votes: "[Place]’s public and its recorded votes are divided on [topic]."', () => {
    const f = facts({ against: 283, for: 14, split: 44, silent: 1487 }, scope, votes(2, 10))
    // Votes went with the public here, so the title is not divided; flip them for the other way.
    expect(text('data-centers', f, scope, 'data centers')).not.toMatch(/divided/)
    const g = facts({ against: 283, for: 14, split: 44, silent: 1487 }, scope, votes(10, 2))
    expect(text('data-centers', g, scope, 'data centers')).toBe(`${place}’s public and its recorded votes are divided on data centers.`)
  })

  it('residents who spoke, split within themselves: "were divided on [topic]"', () => {
    const f = facts({ against: 30, for: 30, split: 10, silent: 0 }, scope)
    expect(text('short-term-rentals', f, scope, 'short-term rentals')).toBe(`In meetings we've read in ${place}, residents who spoke were divided on short-term rentals.`)
  })

  it('Compare: All names both groups; Officials names officials (split and one-sided)', () => {
    const split = { against: 30, for: 30, split: 10, silent: 0 }
    const all = facts(split, scope, { reading: 'v4', side: 'all' })
    const council = facts(split, scope, { reading: 'v4', side: 'council' })
    expect(text('short-term-rentals', all, scope, 'short-term rentals')).toBe(`In meetings we've read in ${place}, residents and officials who spoke were divided on short-term rentals.`)
    expect(text('short-term-rentals', council, scope, 'short-term rentals')).toBe(`In meetings we've read in ${place}, officials who voted were divided on short-term rentals.`)
    const lean = { against: 40, for: 5, split: 5, silent: 0 }
    const allLean = facts(lean, scope, { reading: 'v4', side: 'all', meetings: 60 })
    const councilLean = facts(lean, scope, { reading: 'v4', side: 'council', meetings: 60 })
    expect(text('short-term-rentals', allLean, scope, 'short-term rentals')).toBe(`In most meetings we've read in ${place}, residents and officials who spoke wanted limits on short-term rentals.`)
    expect(text('short-term-rentals', councilLean, scope, 'short-term rentals')).toBe(`In most meetings we've read in ${place}, officials who voted wanted limits on short-term rentals.`)
  })
})

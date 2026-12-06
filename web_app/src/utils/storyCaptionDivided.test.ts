import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { CAPTION_COPY, captionText, pickCaption, splitSentence, strongVerbNote, voiceOf } from './storyCaption'
import { questionPositions, topicPositions } from './topicPositions'

// "Divided" titles name who is divided, and a one-sided title names whose view it is (#2135). Test stand-ins, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }
const al: StoryScope = { stateCode: 'AL', stateName: 'Alabama', city: null }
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
const text = (slug: string, f: TopicCaptionFacts, s: StoryScope, words?: ReturnType<typeof questionPositions>) =>
  captionText(pickCaption(slug, f, s, words), CAPTION_COPY[slug]?.topic ?? slug)
const votes = (f: number, a: number) => ({ votes: { decisions: f + a, for: 0, against: 0, decisions_for: f, decisions_against: a } })
const against = { against: 24, for: 2, split: 2, silent: 400 }

describe('officials vs the public (b): who is divided is in the title', () => {
  it.each([
    ['nation', nat, 'In America, the public and officials are divided on data centers.'],
    ['state', al, 'In Alabama, the public and officials are divided on data centers.'],
    ['city', tus, 'In Tuscaloosa, Alabama, the public and officials are divided on data centers.'],
  ])('%s', (_n, scope, want) => {
    // A reading with no majority side, officials against the public in 23 meetings.
    expect(text('data-centers', facts({ against: 1, for: 1, split: 0, silent: 20 }, scope, { disagreement_meetings: 23, disagreement_states: 3, side: 'public', reading: 'v4' }), scope)).toBe(want)
  })

  it('a place whose readings say which way the public leaned gets the position title, which names the public', () => {
    const f = facts({ against: 20, for: 2, split: 1, silent: 40 }, nat, { disagreement_meetings: 23, side: 'public', reading: 'v4' })
    expect(text('guns', f, nat)).toBe('America’s public mostly opposes gun control.')
  })
})

describe('recorded votes vs the public (#1781)', () => {
  it.each([
    ['nation', nat, 'In America, the public and the recorded votes are divided on data centers.'],
    ['state', al, 'In Alabama, the public and the recorded votes are divided on data centers.'],
    ['city', tus, 'In Tuscaloosa, Alabama, the public and the recorded votes are divided on data centers.'],
  ])('%s', (_n, scope, want) => {
    expect(text('data-centers', facts(against, scope, votes(7, 2)), scope)).toBe(want)
  })
})

describe('a split within the public', () => {
  it.each([
    ['nation', nat, 'America’s public is divided on gun control.'],
    ['state', al, 'The public in Alabama is divided on gun control.'],
    ['city', tus, 'The public in Tuscaloosa, Alabama is divided on gun control.'],
  ])('%s', (_n, scope, want) => {
    expect(text('guns', facts({ against: 20, for: 19, split: 6, silent: 300 }, scope, { side: 'public', reading: 'v4' }), scope)).toBe(want)
  })

  it('Compare: All says "the public and officials ... are split"', () => {
    const f = (scope: StoryScope) => facts({ against: 20, for: 19, split: 6, silent: 300 }, scope, { side: 'all', reading: 'v4' })
    expect(text('guns', f(nat), nat)).toBe('America’s public and officials are split on gun control.')
    expect(text('guns', f(al), al)).toBe('The public and officials in Alabama are split on gun control.')
    expect(text('guns', f(tus), tus)).toBe('The public and officials in Tuscaloosa, Alabama are split on gun control.')
  })

  it('Compare: Voting officials names the officials', () => {
    expect(text('guns', facts({ against: 20, for: 19, split: 6, silent: 300 }, al, { side: 'council', reading: 'v4' }), al)).toBe('Officials in Alabama are divided on gun control.')
  })

  it('the Positions headline says the same', () => {
    expect(splitSentence('America', 'gun control', 'public')).toBe('America’s public is divided on gun control.')
    expect(splitSentence('Alabama', 'gun control', 'public')).toBe('The public in Alabama is divided on gun control.')
    expect(splitSentence('Tuscaloosa, Alabama', 'gun control', 'both')).toBe('The public and officials in Tuscaloosa, Alabama are split on gun control.')
    expect(splitSentence('Alabama', 'gun control', 'officials')).toBe('Officials in Alabama are divided on gun control.')
  })
})

describe('a one-sided title says whose view it is, as Compare chose', () => {
  it('the public', () => {
    expect(text('data-centers', facts(against, al, { side: 'public', reading: 'v4' }), al)).toBe('The public in Alabama hates data centers.')
  })
  it('voting officials: plural verbs', () => {
    expect(text('data-centers', facts(against, al, { side: 'council', reading: 'v4' }), al)).toBe('Officials in Alabama hate data centers.')
  })
  it('all: the public and officials together', () => {
    expect(text('data-centers', facts(against, nat, { side: 'all', reading: 'v4' }), nat)).toBe('America’s public and officials mostly oppose data centers.')
  })
  it('a chosen question drops hates/loves and names the voice', () => {
    const site = questionPositions(topicPositions('homelessness'), 'approve the proposed location for a homeless shelter')
    const f = facts({ against: 60, for: 5, split: 3, silent: 1900 }, nat, { topic: 'homelessness', side: 'public', reading: 'v4', proposition: 'p5-site' })
    expect(text('homelessness', f, nat, site)).toMatch(/^On homelessness, America’s public mostly opposes plans to approve/)
  })
  it('voiceOf reads the facts', () => {
    expect(voiceOf(null)).toBe('public')
    expect(voiceOf({ side: 'council', reading: 'v4' })).toBe('officials')
    expect(voiceOf({ side: 'all', reading: 'v4' })).toBe('both')
    expect(voiceOf({ side: 'all', reading: 'v1' })).toBe('public')
  })
})

describe('"How we counted" matches the wording', () => {
  it('names who is divided and whose view a title states', () => {
    const note = strongVerbNote('data-centers')!
    expect(note).toContain('the public and the recorded votes are divided')
    expect(note).toContain('the public and officials are divided')
    expect(note).toContain('whose view it is')
    expect(note).not.toContain('it reads "is divided on"')
  })
})

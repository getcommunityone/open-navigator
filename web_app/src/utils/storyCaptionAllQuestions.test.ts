import { describe, expect, it } from 'vitest'
import type { TopicCaptionFacts } from '../api/topics'
import type { StoryScope } from './dataStory'
import { ALL_QUESTIONS, ALL_QUESTIONS_TEAL_SIDE, PROPOSITION_DIRECTION, topicSidesFromColour } from './propositionColor'
import { CAPTION_COPY, captionText, pickCaption } from './storyCaption'

// #2839: the All questions reading counts by colour (teal = for, red = against, #2592); the headline speaks of the
// topic's own sides. Test stand-ins, not warehouse figures.
const nat: StoryScope = { stateName: null, city: null }

function facts(lean: { against: number; for: number; split: number; silent: number }, over: Partial<TopicCaptionFacts> = {}): TopicCaptionFacts {
  return {
    topic: 'x',
    topic_id: 1,
    scope: { level: 'national', state_code: null, state: null, city: null },
    meetings: lean.against + lean.for + lean.split + lean.silent + 100,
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
    reading: 'v4',
    side: 'public',
    ...over,
  } as TopicCaptionFacts
}
const title = (slug: string, f: TopicCaptionFacts) => captionText(pickCaption(slug, f, nat), CAPTION_COPY[slug].topic)

const colour = { against: 7, for: 64, split: 13, silent: 483 }
const wanted = (t: string) => expect(t).toMatch(/residents who spoke were for /)
const opposed = (t: string) => {
  expect(t).not.toMatch(/were for /)
  expect(t).toMatch(/residents who spoke were against /)
}

describe('All questions headline uses the topic\'s own sides (#2839)', () => {
  it('Flock: red is against the cameras (#3534), so a red majority is never "were for" (#4365)', () => {
    for (const slug of ['flock', 'license-plate-readers']) {
      const f = facts({ against: 70, for: 7, split: 13, silent: 502 }, { proposition: ALL_QUESTIONS })
      opposed(title(slug, f))
      expect(pickCaption(slug, f, nat).basis).toContain('70 against the cameras')
      wanted(title(slug, facts(colour, { proposition: ALL_QUESTIONS })))
    }
  })
  it('short-term rentals: teal is the rules side, so a teal majority wants limits', () => {
    expect(title('short-term-rentals', facts({ against: 20, for: 160, split: 42, silent: 1531 }, { proposition: ALL_QUESTIONS }))).toBe("In most meetings we've read in America, residents who spoke wanted limits on short-term rentals.")
  })
  it('Flock on one question is unchanged: for there is for that question', () => {
    const t = title('flock', facts(colour, { proposition: 'license-plate-readers.p1-procure' }))
    expect(t).toMatch(/residents who spoke were for /)
  })
  it('data centers under All questions are unchanged: teal is for the data center', () => {
    const t = title('data-centers', facts({ against: 64, for: 7, split: 13, silent: 483 }, { proposition: ALL_QUESTIONS }))
    expect(t).toMatch(/residents who spoke were against /)
  })
  it('swaps official and wider counts too, and leaves other answers as they are', () => {
    const f = facts(colour, {
      proposition: ALL_QUESTIONS,
      public_against_states: 5,
      official_for_meetings: 18,
      official_against_meetings: 104,
      wider: [{ level: 'national', state_code: null, state: null, lean_meetings: 10, public_against_meetings: 1, public_against_states: 1, public_for_meetings: 9, disagreement_meetings: 0 }],
    })
    const s = topicSidesFromColour('short-term-rentals', f)
    expect([s.public_for_meetings, s.public_against_meetings]).toEqual([7, 64])
    expect([s.official_for_meetings, s.official_against_meetings]).toEqual([104, 18])
    expect([s.wider![0].public_for_meetings, s.wider![0].public_against_meetings]).toEqual([1, 9])
    // The red side's state count has no teal twin, so it is dropped rather than credited to the wrong side.
    expect(s.public_against_states).toBeNull()
    expect(s.wider![0].public_against_states).toBeNull()
    expect(topicSidesFromColour('data-centers', f)).toBe(f)
    expect(topicSidesFromColour('flock', f)).toBe(f)
    expect(topicSidesFromColour('short-term-rentals', { ...f, proposition: 'short-term-rentals.p3-moratorium-cap' }).public_for_meetings).toBe(64)
  })
  it('every topic that merges by colour has a side, and it is the one its colours give', () => {
    const topics = new Set(Object.keys(PROPOSITION_DIRECTION).map((slug) => slug.split('.')[0]))
    for (const t of topics) expect(ALL_QUESTIONS_TEAL_SIDE[t!], t).toBeDefined()
    expect(ALL_QUESTIONS_TEAL_SIDE).toEqual({
      'data-centers': 'for',
      'homelessness-and-shelters': 'for',
      'homeless-encampments': 'against',
      'license-plate-readers': 'for',
      flock: 'for',
      'short-term-rentals': 'against',
      'traffic-safety': 'for',
    })
  })
})

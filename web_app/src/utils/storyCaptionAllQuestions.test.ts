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
    meetings: 3000,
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

// Teal 64, red 7: under All questions for Flock, 64 meetings backed limits or removal (against the cameras).
const colour = { against: 7, for: 64, split: 13, silent: 483 }

describe('All questions headline uses the topic\'s own sides (#2839)', () => {
  it('Flock: a teal majority (limits and removal) is against the cameras, never "loves"', () => {
    for (const slug of ['flock', 'license-plate-readers']) {
      const t = title(slug, facts(colour, { proposition: ALL_QUESTIONS }))
      expect(t).not.toMatch(/loves|wants/)
      expect(t).toMatch(/hates|opposes/)
    }
  })
  it('Flock on one question is unchanged: for there is for that question', () => {
    const t = title('flock', facts(colour, { proposition: 'license-plate-readers.p1-procure' }))
    expect(t).toMatch(/loves|wants/)
  })
  it('data centers under All questions are unchanged: teal is for the data center', () => {
    const t = title('data-centers', facts({ against: 64, for: 7, split: 13, silent: 483 }, { proposition: ALL_QUESTIONS }))
    expect(t).toMatch(/hates|opposes/)
  })
  it('swaps official and wider counts too, and leaves other answers as they are', () => {
    const f = facts(colour, {
      proposition: ALL_QUESTIONS,
      public_against_states: 5,
      official_for_meetings: 18,
      official_against_meetings: 104,
      wider: [{ level: 'national', state_code: null, state: null, lean_meetings: 10, public_against_meetings: 1, public_against_states: 1, public_for_meetings: 9, disagreement_meetings: 0 }],
    })
    const s = topicSidesFromColour('flock', f)
    expect([s.public_for_meetings, s.public_against_meetings]).toEqual([7, 64])
    expect([s.official_for_meetings, s.official_against_meetings]).toEqual([104, 18])
    expect([s.wider![0].public_for_meetings, s.wider![0].public_against_meetings]).toEqual([1, 9])
    // The red side's state count has no teal twin, so it is dropped rather than credited to the wrong side.
    expect(s.public_against_states).toBeNull()
    expect(s.wider![0].public_against_states).toBeNull()
    expect(topicSidesFromColour('data-centers', f)).toBe(f)
    expect(topicSidesFromColour('flock', { ...f, proposition: 'license-plate-readers.p2-limits' }).public_for_meetings).toBe(64)
  })
  it('every topic that merges by colour says which side teal is', () => {
    const topics = new Set(Object.keys(PROPOSITION_DIRECTION).map((slug) => slug.split('.')[0]))
    for (const t of topics) expect(ALL_QUESTIONS_TEAL_SIDE[t], t).toBeDefined()
  })
})

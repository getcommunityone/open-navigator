import { describe, expect, it } from 'vitest'
import { COMMENT_KEY, COMMENT_NOTE, COVERAGE_NOTE, OFFICIALS_ONLY_LABEL, READING_NOTE, RING_LABEL, ringRadiusSteps, STATE_GRID_CAPTION_MEETINGS, STATE_GRID_CAPTION_SPEAKERS, commentsLine, officialsLine, placeWords } from './countyMapWords'
import { MEETINGS_NO_STANCE_LABEL, NO_MEETINGS_LABEL, NO_RECORDINGS_LABEL, QUIET_LABEL, PUBLIC_AGAINST_LABEL } from '../home/StoryStatesMap'

// Our own terms for how the data is made. A reader's key, hover line and note never use them (#1769).
const OUR_TERMS = /\bcues?\b|caption|classif|stance|on record|eligible|\bbands?\b|wording/i

describe('the state map key in a reader’s words (#1769)', () => {
  it('names the three kinds of public comment', () => {
    expect(COMMENT_KEY.for).toBe('Public comments with words of support')
    expect(COMMENT_KEY.against).toBe('Public comments with words of opposition')
    expect(COMMENT_KEY.other).toBe('Other public comments')
  })

  it('names the officials-only color and the circle', () => {
    expect(OFFICIALS_ONLY_LABEL).toBe('Only officials’ position is known (see the table)')
    expect(RING_LABEL).toBe('Circle: a city or town with meetings (bigger = more meetings)')
  })

  it('names the entries every map shares', () => {
    expect(PUBLIC_AGAINST_LABEL).toBe('The public was mostly against at a meeting')
    expect(MEETINGS_NO_STANCE_LABEL).toBe('Came up at meetings, no side known (darker = more meetings)')
    expect(NO_MEETINGS_LABEL).toBe('Not in the meetings we have recorded')
    expect(QUIET_LABEL).toBe('We record meetings here; this didn’t come up')
    expect(NO_RECORDINGS_LABEL).toBe('No recordings from here yet (empty outline)')
  })

  it('uses none of our own terms in the key or the notes', () => {
    for (const s of [...Object.values(COMMENT_KEY), OFFICIALS_ONLY_LABEL, RING_LABEL, PUBLIC_AGAINST_LABEL, MEETINGS_NO_STANCE_LABEL, NO_MEETINGS_LABEL, QUIET_LABEL, NO_RECORDINGS_LABEL, COVERAGE_NOTE, COMMENT_NOTE, READING_NOTE]) {
      expect(s).not.toMatch(OUR_TERMS)
    }
  })

  it('says in the note that a color is the comment’s tone, not a count of who is for or against', () => {
    expect(COMMENT_NOTE).toContain('sorted by its words')
    expect(COMMENT_NOTE).toContain('not a count of who is for or against data centers')
    expect(READING_NOTE).toContain('transcript')
  })
})

describe('commentsLine: a place’s public comments, only what was found', () => {
  it('is null with no comment', () => {
    expect(commentsLine({})).toBeNull()
    expect(commentsLine({ caption_comments: 0, caption_for_cues: 0, caption_against_cues: 0 })).toBeNull()
  })

  it('says in words when no comment could be sorted, and states no 0', () => {
    const line = commentsLine({ caption_comments: 1, caption_for_cues: 0, caption_against_cues: 0 })
    expect(line).toBe('1 public comment, with no clear side.')
    expect(line).not.toMatch(/\b0\b/)
  })

  it('names each kind that was found', () => {
    expect(commentsLine({ caption_comments: 5, caption_for_cues: 2, caption_against_cues: 1 })).toBe(
      '5 public comments: 2 with words of support, 1 with words of opposition, 2 other.',
    )
  })

  it('leaves out a kind that was not found', () => {
    const line = commentsLine({ caption_comments: 1204, caption_for_cues: 0, caption_against_cues: 4 })
    expect(line).toBe('1,204 public comments: 4 with words of opposition, 1,200 other.')
    expect(line).not.toMatch(/\b0\b/)
  })

  it('says "all" when every comment is of one kind', () => {
    expect(commentsLine({ caption_comments: 3, caption_for_cues: 3, caption_against_cues: 0 })).toBe('3 public comments, all with words of support.')
    expect(commentsLine({ caption_comments: 1, caption_for_cues: 0, caption_against_cues: 1 })).toBe('1 public comment, with words of opposition.')
  })

  it('never counts more of a kind than there are comments', () => {
    // A served row can carry more cues than comments; the line never prints a negative "other".
    expect(commentsLine({ caption_comments: 2, caption_for_cues: 2, caption_against_cues: 1 })).not.toMatch(/-\d/)
  })
})

describe('officialsLine: what officials did, only what was found', () => {
  it('is null when nothing is known and the place has no comments either', () => {
    expect(officialsLine({}, false)).toBeNull()
  })

  it('says the position is not known when the place has comments', () => {
    expect(officialsLine({}, true)).toBe('Officials’ position is not known.')
  })

  it('names each reading that was found, with no 0', () => {
    const line = officialsLine({ official_for_meetings: 2, official_against_meetings: 0, official_divided_meetings: 1 }, true)
    expect(line).toBe('Officials were supportive in 2 meetings, divided or unclear in 1 meeting.')
    expect(line).not.toMatch(/\b0\b/)
  })
})

describe('placeWords: one place’s part of the hover line', () => {
  it('joins the comments and the officials', () => {
    expect(placeWords({ caption_comments: 1 })).toBe('1 public comment, with no clear side. Officials’ position is not known.')
  })

  it('is empty when the place has nothing to add', () => {
    expect(placeWords({})).toBe('')
  })

  it('uses none of our own terms', () => {
    expect(placeWords({ caption_comments: 9, caption_for_cues: 2, caption_against_cues: 3, official_for_meetings: 1 })).not.toMatch(OUR_TERMS)
  })
})

describe('state grid caption (#2264)', () => {
  it('never says a square is a meeting', () => {
    for (const c of [STATE_GRID_CAPTION_SPEAKERS, STATE_GRID_CAPTION_MEETINGS]) {
      expect(c).not.toMatch(/each square is/i)
      expect(c).toMatch(/share/)
    }
  })
})

describe('ringRadiusSteps (#2342)', () => {
  it('makes the busiest town clearly bigger: area follows the count', () => {
    expect(ringRadiusSteps(9, 9, false)).toBeCloseTo(2.4)
    expect(ringRadiusSteps(9, 9, false)).toBeGreaterThanOrEqual(2 * ringRadiusSteps(1, 9, false))
    expect(ringRadiusSteps(0, 9, false)).toBe(0.5)
  })
  it('keeps the page own town at least one step wide', () => {
    expect(ringRadiusSteps(0, 9, true)).toBe(1)
    expect(ringRadiusSteps(9, 9, true)).toBeCloseTo(2.4)
  })
})

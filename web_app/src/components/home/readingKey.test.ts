import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { BOX_COLORS, MEETING_GREYS } from './storyColors'
import { READING_WORDS, areaReading, readingFill, readingLine, sumReadings, topicReadingKey, type AreaReading } from './readingKey'
import { topicStanceForMap } from '../../utils/topicStance'
import type { TopicStanceMap } from '../../api/topics'

const r = (o: Partial<AreaReading>): AreaReading => ({ read: 5, for: 0, against: 0, split: 0, silent: 0, publishable: true, ...o })

describe('readingFill: the one colour rule (#2016)', () => {
  it('colours teal or red only where publishable, by the majority of for vs against', () => {
    expect(readingFill(r({ for: 4, against: 1 }))).toBe('for')
    expect(readingFill(r({ for: 1, against: 4 }))).toBe('against')
  })
  it('is plum for a tie, a split, silence, or nothing for or against', () => {
    expect(readingFill(r({ for: 2, against: 2 }))).toBe('neutral')
    // Alabama homelessness, 2026-12-05: 2 for, 1 against, 145 silent is talked about, not mostly for
    expect(readingFill(r({ for: 2, against: 1, silent: 145 }))).toBe('neutral')
    expect(readingFill(r({ for: 3, against: 1, split: 2 }))).toBe('neutral')
    expect(readingFill(r({ split: 4 }))).toBe('neutral')
    expect(readingFill(r({ silent: 5 }))).toBe('neutral')
  })
  it('never implies a side below the floor or when not validated', () => {
    expect(readingFill(r({ for: 3, against: 0, publishable: false, publishReason: 'below_floor' }))).toBe('neutral')
    expect(readingFill(r({ for: 3, publishable: false, publishReason: 'not_validated' }))).toBe('neutral')
  })
  it('is null (grey by meetings) with no meeting read', () => {
    expect(readingFill(r({ read: 0 }))).toBeNull()
    expect(readingFill(null)).toBeNull()
  })
  it('plum is the shared plum, not grey', () => {
    expect(BOX_COLORS.neutral).not.toBe(BOX_COLORS.meetings)
    expect(MEETING_GREYS).not.toContain(BOX_COLORS.neutral)
  })
  it('a county from its governments is publishable only if every read government is', () => {
    const ok = r({ for: 3, publishable: true })
    const low = r({ for: 1, publishable: false, publishReason: 'below_floor' })
    expect(sumReadings([ok, ok]).publishable).toBe(true)
    expect(sumReadings([ok, low]).publishable).toBe(false)
    expect(sumReadings([]).publishable).toBe(false)
  })
  it('maps an API area row', () => {
    const a = areaReading({ area_level: 'county', area_id: '01001', axis: 'public', meetings_read: 6, meetings_enough_evidence: 6, for_meetings: 4, against_meetings: 1, split_meetings: 1, silent_meetings: 0, publishable: true })
    expect(readingFill(a)).toBe('for')
  })
})

describe('readingLine', () => {
  it('says not checked yet where the side is not validated', () => {
    expect(readingLine(r({ publishable: false, publishReason: 'not_validated' }), 'council')).toMatch(/not checked yet/)
  })
  it('states only real counts and is null with none read', () => {
    expect(readingLine(r({ read: 0 }), 'public')).toBeNull()
    expect(readingLine(r({ read: 5, for: 3, against: 1, split: 1 }), 'public')).toBe(
      '5 meetings read for the public’s position: mostly for in 3 · mostly against in 1 · split in 1.',
    )
  })
})

describe('one key for the national, state and county maps (#2016)', () => {
  const entries = (k: ReturnType<typeof topicReadingKey>) => k.map((i) => ({ key: i.key, label: i.label, color: i.color }))
  it('has the same entries, in the same order, with the shared colours', () => {
    const national = topicReadingKey({ notChecked: false })
    const state = topicReadingKey({ notChecked: false })
    const county = topicReadingKey({ notChecked: false })
    expect(entries(state)).toEqual(entries(national))
    expect(entries(county)).toEqual(entries(national))
    expect(entries(national).map((e) => e.key)).toEqual(['against', 'for', 'neutral', 'meetings', 'empty'])
    const byKey = Object.fromEntries(national.map((i) => [i.key, i]))
    expect(byKey.for!.color).toBe(BOX_COLORS.for)
    expect(byKey.against!.color).toBe(BOX_COLORS.against)
    expect(byKey.neutral!.color).toBe(BOX_COLORS.neutral)
    expect(byKey.meetings!.ramp).toBe(MEETING_GREYS)
    expect(byKey.neutral!.label).toBe(READING_WORDS.neutral)
  })
  it('adds the same "not checked yet" entry everywhere', () => {
    const k = topicReadingKey({ notChecked: true })
    expect(k.map((i) => i.key)).toContain('not-checked')
    expect(String(k.find((i) => i.key === 'not-checked')!.label)).toMatch(/not checked yet/i)
    expect(k.find((i) => i.key === 'not-checked')!.color).toBe(BOX_COLORS.neutral)
  })
  it('is what each of the three maps builds its key from', () => {
    const src = (f: string) => readFileSync(join(__dirname, '..', f), 'utf8')
    expect(src('home/StoryStatesMap.tsx')).toMatch(/positionReading \? topicReadingKey\(positionReading\)/)
    expect(src('stance/StoryCountyMap.tsx')).toMatch(/\.\.\.topicReadingKey\(\{ notChecked \}\)/)
  })
})

describe('topicStanceForMap on a v4 reading', () => {
  const map = (by: Partial<TopicStanceMap['by_state'][number]>[]): TopicStanceMap => ({
    topic_id: 1,
    available: true,
    reading: 'v4',
    by_state: by.map((b) => ({ state_code: 'AL', state: 'Alabama', meetings: 10, lean_meetings: 0, public_against_meetings: 0, public_for_meetings: 0, no_side_meetings: 0, disagreement_meetings: 0, ...b })),
  })
  it('fills teal only where publishable, plum where read but not, and omits unread states', () => {
    const out = topicStanceForMap(
      map([
        { state_code: 'AL', lean_meetings: 6, public_for_meetings: 5, public_against_meetings: 1, publishable: true },
        { state_code: 'GA', lean_meetings: 2, public_for_meetings: 2, publishable: false, publish_reason: 'below_floor' },
        { state_code: 'TX', lean_meetings: 0, publishable: false, publish_reason: 'no_reading' },
      ]),
    )!
    expect(out.map((s) => [s.state_code, s.readingFill])).toEqual([['AL', 'for'], ['GA', 'neutral']])
    expect(out[1]!.speakers_for).toBe(0)
  })
})

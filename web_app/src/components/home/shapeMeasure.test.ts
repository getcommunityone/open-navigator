import { describe, expect, it } from 'vitest'
import type { TopicAreaReading, TopicStanceMap } from '../../api/topics'
import { topicStanceForMap } from '../../utils/topicStance'
import { areaReading, readingColor } from './readingKey'
import { BOX_COLORS } from './storyColors'
import { leanBand, leanLine, solidColour, acrossStateNote, areaMeasure, areaSlotColours, calloutFor, countyFills, countyMeasures, countySourceNote, countyFillOpacity, INHERITED_OPACITY, sharedColourLine, fillStops, fitFrame, rankOf, rankStrip, stateSlotColours } from './shapeMeasure'

// Counts as the API serves them: 6 meetings read, all 6 for the "against" side (the test's own rows, not served data).
const stateMap = (over: Partial<TopicStanceMap['by_state'][number]> = {}): TopicStanceMap => ({
  topic_id: 1,
  reading: 'v4',
  available: true,
  by_state: [{ state_code: 'AL', state: 'Alabama', meetings: 8, lean_meetings: 6, public_against_meetings: 6, public_for_meetings: 0, no_side_meetings: 0, silent_meetings: 2, disagreement_meetings: 0, publishable: true, ...over }],
})
const area = (id: string, o: Partial<TopicAreaReading> = {}): TopicAreaReading => ({
  area_level: 'county',
  area_id: id,
  axis: 'public',
  meetings_read: 6,
  meetings_enough_evidence: 6,
  for_meetings: 0,
  against_meetings: 6,
  split_meetings: 0,
  silent_meetings: 0,
  publishable: true,
  ...o,
})

describe('one measure at both levels (#2420)', () => {
  it('a state and a county with the same readings get the same fill, thin flag and colours', () => {
    const st = topicStanceForMap(stateMap(), 'public', { compare: 'public', neutral: 'exclude' })![0]!
    const m = areaMeasure(areaReading(area('01001')), 'exclude')
    expect(st.readingFill).toBe('against')
    expect(m.fill).toBe(st.readingFill)
    expect(m.thin).toBe(st.readingThin ?? false)
    const stateColours = stateSlotColours({ st, meetings: 8, maxMeetings: 8, hasStance: true, byMeetings: true, restrict: false })
    expect(areaSlotColours(m, false)).toEqual(stateColours)
    // Both headline numbers are the same count of meetings that took a side.
    expect(m.sided).toBe(st.speakers_for + st.speakers_against)
  })

  it('counties below the floor carry no side, so the state keeps its national colour and the note says so', () => {
    const rows = [area('01001', { meetings_enough_evidence: 3, against_meetings: 3, publishable: false }), area('01003', { meetings_enough_evidence: 3, against_meetings: 3, publishable: false })]
    const counties = countyMeasures({ byCounty: rows, placesByCounty: new Map(), compare: 'public', officialsValidated: false, neutral: 'exclude' })
    expect([...counties.values()].every((c) => c.sided === 0)).toBe(true)
    const st = topicStanceForMap(stateMap(), 'public', { compare: 'public', neutral: 'exclude' })![0]!
    expect(st.readingFill).toBe('against')
    const note = acrossStateNote('Alabama', { against: st.speakers_against, for: st.speakers_for })
    expect(note).toBe('Across Alabama: 6 against; not yet placed on counties.')
    expect(note).not.toMatch(/No public comments/i)
  })

  it('a county with no API row is the sum of the governments placed in it', () => {
    const counties = countyMeasures({
      byCounty: [],
      placesByCounty: new Map([['01001', [{ lean_meetings: 3, speakers_against: 3, publishable: true }, { lean_meetings: 3, speakers_against: 3, publishable: true }]]]),
      compare: 'public',
      officialsValidated: false,
      neutral: 'exclude',
    })
    expect(counties.get('01001')?.fill).toBe('against')
    expect(counties.get('01001')?.sided).toBe(6)
  })
})

describe('fills, rank and callout', () => {
  it('draws one colour flat and a split as hard-edged stops', () => {
    expect(fillStops(['#a', '#a', '#a'])).toEqual({ flat: '#a' })
    expect(fillStops(['#a', '#a', '#b', '#b'])).toEqual({
      stops: [
        { offset: 0, colour: '#a' },
        { offset: 0.5, colour: '#b' },
      ],
    })
  })

  it('ranks only areas with a side; ties share a rank; none is never last', () => {
    const v = new Map([['AL', 6], ['GA', 6], ['TX', 2], ['WY', 0]])
    expect(rankOf(v, 'AL')).toEqual({ rank: 1, total: 3 })
    expect(rankOf(v, 'GA')).toEqual({ rank: 1, total: 3 })
    expect(rankOf(v, 'TX')).toEqual({ rank: 3, total: 3 })
    expect(rankOf(v, 'WY')).toBeNull()
    expect(rankStrip(v, 'TX')).toEqual({ bars: [1, 1, 1 / 3], at: 2 })
  })

  it('states a real headline, its rank and the split; an em dash where no side is shown', () => {
    const c = calloutFor({ name: 'Alabama', sided: 6, against: 6, for: 0, rank: { rank: 2, total: 9 }, among: 'states', unit: 'meetings' })
    expect(c).toMatchObject({ title: 'Alabama', value: '6', split: '6 against', rank: '#2 of 9 states' })
    const none = calloutFor({ name: 'Autauga County', sided: 0, against: 0, for: 0, rank: null, among: 'counties', unit: 'meetings', line: '3 meetings read.' })
    expect(none).toMatchObject({ value: '—', rank: null, split: null, line: '3 meetings read.' })
  })

  it('fits any box to the map’s own aspect so the frame never changes shape mid-flight', () => {
    const [, , w, h] = fitFrame([100, 100, 160, 260], 983 / 618)
    expect(w / h).toBeCloseTo(983 / 618, 5)
    const [, , w2, h2] = fitFrame([0, 0, 900, 100], 983 / 618)
    expect(w2 / h2).toBeCloseTo(983 / 618, 5)
  })
})

describe('counties are colour coded by state on Comments (#2431)', () => {
  const st = topicStanceForMap(stateMap(), 'public', { compare: 'public', neutral: 'exclude' })![0]!
  const stateSlots = stateSlotColours({ st, meetings: 8, maxMeetings: 8, hasStance: true, byMeetings: true, restrict: false })
  const stateColour = solidColour(stateSlots, false)

  it('a county with its own reading takes it; every other county takes the one solid state colour, none is blank', () => {
    const counties = countyMeasures({ byCounty: [area('01001', { against_meetings: 0, for_meetings: 6 })], placesByCounty: new Map(), compare: 'public', officialsValidated: false, neutral: 'exclude' })
    const own = new Map([...counties].flatMap(([id, m]) => { const c = areaSlotColours(m, false); return c ? [[id, c] as const] : [] }))
    const fills = countyFills(['01001', '01003', '01005'], own, stateColour)
    expect(fills.get('01001')).toMatchObject({ own: true })
    expect(fills.get('01001')!.colour).not.toEqual(stateColour)
    expect(fills.get('01003')).toEqual({ colour: stateColour, own: false })
    expect(fills.get('01005')).toEqual({ colour: stateColour, own: false })
    expect([...fills.values()].every((f) => typeof f.colour === 'string' && f.colour.length > 0)).toBe(true)
  })

  it("says which counties carry their own reading and which show the state's", () => {
    const fills = countyFills(['a', 'b', 'c'], new Map([['a', ['#f00']]]), '#00f')
    expect(countySourceNote('Alabama', fills)).toBe("1 of 3 counties carry their own reading (solid); the other 2 show Alabama's overall lean (pale).")
    expect(countySourceNote('Alabama', countyFills(['a', 'b'], new Map(), '#00f'))).toBe("No county has a reading of its own yet; every county shows Alabama's overall lean, drawn pale.")
    expect(countySourceNote('Alabama', countyFills(['a'], new Map([['a', ['#f00']]]), '#00f'))).toBeNull()
    expect(sharedColourLine('Alabama')).toContain("Alabama's")
  })
})

describe('one solid colour, never a left-to-right split (#2431)', () => {
  const against = readingColor('against', false, false)
  const forC = readingColor('for', false, false)
  const slots = (a: number, f: number) => [...new Array<string>(a).fill(against), ...new Array<string>(f).fill(forC), ...new Array<string>(40 - a - f).fill(BOX_COLORS.none)]

  it('a state that leaned against is one red; leaned for is one teal; an even split is the neutral colour', () => {
    expect(solidColour(slots(33, 7), false)).toBe(against)
    expect(solidColour(slots(7, 33), false)).toBe(forC)
    expect(solidColour(slots(20, 20), false)).toBe(BOX_COLORS.neutral)
    expect(solidColour(slots(25, 15), false)).toBe(against)
  })

  it('no side is grey, and a thin (leaned) reading keeps its lighter tone', () => {
    expect(solidColour(new Array<string>(40).fill(BOX_COLORS.meetings), false)).toBe(BOX_COLORS.meetings)
    const thin = readingColor('against', true, false)
    expect(solidColour(new Array<string>(40).fill(thin), false)).toBe(thin)
  })

  it('states the band in words from the real counts', () => {
    expect(leanBand(18, 4)).toBe('mostly against')
    expect(leanBand(14, 8)).toBe('leaned against')
    expect(leanBand(11, 11)).toBe('split')
    expect(leanBand(3, 19)).toBe('mostly for')
    expect(leanBand(0, 0)).toBeNull()
    expect(leanLine('Georgia', 18, 4)).toBe('Georgia mostly against: 18 against, 4 for.')
    expect(leanLine('Georgia', 14, 8)).toBe('Georgia leaned against: 14 against, 8 for.')
    expect(leanLine('Georgia', 0, 0)).toBeNull()
  })

  it('draws a county showing its state\'s colour pale, its own reading solid (#2441)', () => {
    const fills = countyFills(['a', 'b'], new Map([['a', ['#f00']]]), '#00f')
    expect(countyFillOpacity(fills.get('a'))).toBe(1)
    expect(countyFillOpacity(fills.get('b'))).toBe(INHERITED_OPACITY)
    expect(INHERITED_OPACITY).toBeLessThan(0.6)
    expect(countyFillOpacity(undefined)).toBe(1)
  })
})

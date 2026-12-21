import { readFileSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import type { TopicAreaReading, TopicStanceMap } from '../../api/topics'
import { topicStanceForMap } from '../../utils/topicStance'
import { bandSides } from '../../utils/boxSplit'
import { areaReading, readingColor, type AreaReading } from './readingKey'
import { BOX_COLORS, MEETING_GREYS } from './storyColors'
import { leanBand, leanLine, solidColour, acrossStateNote, areaMeasure, areaSlotColours, calloutFor, countyFills, countyMeasures, countySourceNote, fillStops, fitFrame, rankOf, stateSlotColours, NEITHER_COLOR, COUNTY_LIGHT, MEETINGS_RAMP, meetingsShade, meetingsKey, MEETINGS_NONE, countyShade, countySolid, threeColour, stateLean, leanColour, drilledMode, drilledCountyFill, COUNTY_LOADING, keepsCountyShading, sideRows, SIDE_ROW_COLORS, noSideCountyFill, meetingsNoSideKey, NO_SIDE_RAMP, isSideless, areaShare, shareFill, shareScale, shareKey, shareLine, shareBasis, sharesServed, sharePct, recordedCountyShares, SHARE_PLAIN_KEY } from './shapeMeasure'
import { withNoSideMeetings } from '../stance/countyMapKey'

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
  })

  it('states a real headline, its rank and the split; an em dash where no side is shown', () => {
    const c = calloutFor({ name: 'Alabama', sided: 6, against: 6, for: 0, rank: { rank: 2, total: 9 }, among: 'states', unit: 'meetings' })
    expect(c).toMatchObject({ title: 'Alabama', value: '6', split: null, label: 'meetings where the public took a side, all against', plainLabel: 'meetings where the public took a side', rank: '#2 of 9 states' })
    const mixed = calloutFor({ name: 'Georgia', sided: 5, against: 3, for: 2, rank: null, among: 'states', unit: 'meetings' })
    expect(mixed).toMatchObject({ label: 'meetings where the public took a side', split: '3 against · 2 for' })
    const none = calloutFor({ name: 'Autauga County', sided: 0, against: 0, for: 0, rank: null, among: 'counties', unit: 'meetings', line: '3 meetings read.' })
    expect(none).toMatchObject({ value: '—', rank: null, split: null, line: '3 meetings read.' })
  })

  it('fits any box to the map’s own aspect so the frame never changes shape mid-flight', () => {
    const [, , w, h] = fitFrame([100, 100, 160, 260], 983 / 618)
    expect(w / h).toBeCloseTo(983 / 618, 5)
    const [, , w2, h2] = fitFrame([0, 0, 900, 100], 983 / 618)
    expect(w2 / h2).toBeCloseTo(983 / 618, 5)
  })

  it('#2605: with a right inset the box fits into the area left of the panel, aspect kept', () => {
    const aspect = 983 / 618
    for (const box of [[100, 100, 160, 260], [0, 0, 900, 100], [300, 50, 420, 140]] as [number, number, number, number][]) {
      const [x, y, w, h] = fitFrame(box, aspect, 0.14, 60, 0.3)
      expect(w / h).toBeCloseTo(aspect, 5)
      // The box's east edge ends left of the panel (the right 30% of the frame), the west edge inside the frame.
      expect(box[2]).toBeLessThanOrEqual(x + w * 0.7 + 1e-9)
      expect(box[0]).toBeGreaterThanOrEqual(x - 1e-9)
      expect(box[1]).toBeGreaterThanOrEqual(y - 1e-9)
      expect(box[3]).toBeLessThanOrEqual(y + h + 1e-9)
    }
    // No inset: the fit is unchanged.
    expect(fitFrame([100, 100, 160, 260], aspect, 0.14, 60, 0)).toEqual(fitFrame([100, 100, 160, 260], aspect))
  })
})

describe('counties without their own reading are grey Unknown (#2468, reverses #2441)', () => {
  const st = topicStanceForMap(stateMap(), 'public', { compare: 'public', neutral: 'exclude' })![0]!
  const stateSlots = stateSlotColours({ st, meetings: 8, maxMeetings: 8, hasStance: true, byMeetings: true, restrict: false })
  const stateColour = solidColour(stateSlots, false)

  it('a county with its own reading takes it; every other county is the one grey, never the state colour', () => {
    const counties = countyMeasures({ byCounty: [area('01001', { against_meetings: 0, for_meetings: 6 })], placesByCounty: new Map(), compare: 'public', officialsValidated: false, neutral: 'exclude' })
    const own = new Map([...counties].flatMap(([id, m]) => { const c = areaSlotColours(m, false); return c ? [[id, c] as const] : [] }))
    const fills = countyFills(['01001', '01003', '01005'], own)
    expect(fills.get('01001')).toMatchObject({ own: true })
    expect(fills.get('01001')!.colour).not.toEqual(NEITHER_COLOR)
    expect(fills.get('01003')).toEqual({ colour: NEITHER_COLOR, own: false })
    expect(fills.get('01003')!.colour).not.toEqual(stateColour)
    expect(fills.get('01005')).toEqual({ colour: NEITHER_COLOR, own: false })
    expect([...fills.values()].every((f) => typeof f.colour === 'string' && f.colour.length > 0)).toBe(true)
  })

  it('says how many counties carry their own reading, and the rest shade by their meetings (#2952), with no borrowed-colour wording', () => {
    const fills = countyFills(['a', 'b', 'c'], new Map([['a', ['#f00']]]))
    expect(countySourceNote('Alabama', fills)).toBe('1 of 3 counties have a reading of their own; the other 2 are shaded by their meetings, plain where none were found.')
    expect(countySourceNote('Alabama', countyFills(['a', 'b'], new Map()))).toBe('No county has a reading of its own yet; counties are shaded by their meetings.')
    expect(countySourceNote('Alabama', countyFills(['a'], new Map([['a', ['#f00']]])))).toBeNull()
    for (const f of [countyFills(['a', 'b'], new Map()), fills]) expect(countySourceNote('Alabama', f)).not.toMatch(/borrow|overall lean|pale|state's colour|Alabama/i)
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

  it('draws every county at full opacity: no pale state colour (#2468)', () => {
    const src = readFileSync(join(__dirname, 'HomeShapeMap.tsx'), 'utf8')
    expect(src).not.toMatch(/fillOpacity=\{countyFillOpacity/)
    expect(src).toMatch(/data-scope-county-label/)
  })
})

describe('a county is for, against, one grey, or light (#2449)', () => {
  const forC = readingColor('for', false, false)
  const againstC = readingColor('against', false, false)
  it('uses the one neither grey, named from the house meetings grey', () => {
    expect(NEITHER_COLOR).toBe(BOX_COLORS.meetings)
    expect(MEETING_GREYS).not.toContain(NEITHER_COLOR)
  })
  it('shades for and against in full, and every other county grey, with or without meetings', () => {
    expect(countyShade('for', 3, false)).toBe(forC)
    expect(countyShade('against', 1, false)).toBe(againstC)
    expect(countyShade('for', 3, true)).toBe(readingColor('for', false, true))
    expect(countyShade('neutral', 4, false)).toBe(NEITHER_COLOR)
    expect(countyShade('question', 4, false)).toBe(NEITHER_COLOR)
    expect(countyShade(null, 9, false)).toBe(NEITHER_COLOR)
    expect(countyShade(null, 0, false)).toBe(NEITHER_COLOR)
  })
  it('draws a county reading in for, against (light for a small sample, #2141) or the grey: no plum, no meeting greys', () => {
    const mk = (over: Partial<AreaReading>) => areaMeasure({ ...areaReading(area('01001', { for_meetings: 1 })), ...over } as AreaReading)
    const colours = new Set<string>()
    for (const m of [
      areaMeasure(areaReading(area('01001', { against_meetings: 0, for_meetings: 6 }))),
      areaMeasure(areaReading(area('01001', { against_meetings: 6, for_meetings: 0 }))),
      areaMeasure(areaReading(area('01001', { against_meetings: 0, for_meetings: 1 }))),
      areaMeasure(areaReading(area('01001', { against_meetings: 0, for_meetings: 0 })), 'include'),
      mk({ publishReason: 'not_validated' }),
    ]) for (const c of areaSlotColours(m, false)) colours.add(c)
    expect([...colours].every((c) => [forC, againstC, readingColor('for', true, false), readingColor('against', true, false), NEITHER_COLOR].includes(c))).toBe(true)
    expect(colours.has(BOX_COLORS.neutral)).toBe(false)
    // one meeting for: the light "for" (#2141)
    expect(areaSlotColours(areaMeasure(areaReading(area('01001', { against_meetings: 0, for_meetings: 1 }))), false)[0]).toBe(readingColor('for', true, false))
  })
  it('a mixed county is grey, a clear lean takes its side', () => {
    const slots = (a: number, f: number) => [...new Array<string>(a).fill(againstC), ...new Array<string>(f).fill(forC)]
    expect(countySolid(slots(20, 20), false)).toBe(NEITHER_COLOR)
    expect(countySolid(slots(30, 10), false)).toBe(againstC)
    expect(countySolid(slots(0, 40), false)).toBe(forC)
    expect(countySolid(new Array<string>(40).fill(NEITHER_COLOR), false)).toBe(NEITHER_COLOR)
  })
  it('a state colour is one of the three; a county with no meetings is also the grey, marked blank', () => {
    expect(threeColour(readingColor('for', true, false), false)).toBe(readingColor('for', true, false))
    expect(threeColour(MEETING_GREYS[2], false)).toBe(NEITHER_COLOR)
    expect(threeColour(BOX_COLORS.neutral, false)).toBe(NEITHER_COLOR)
    expect(threeColour(BOX_COLORS.none, false)).toBe(COUNTY_LIGHT)
    const fills = countyFills(['a', 'b'], new Map(), false, new Map([['a', 5]]))
    expect(fills.get('a')).toEqual({ colour: NEITHER_COLOR, own: false })
    expect(fills.get('b')).toMatchObject({ colour: NEITHER_COLOR, blank: true })
    expect(countySourceNote('Alabama', fills)).toContain('No county has a reading of its own yet')
  })
})

describe('Voting officials stay on shaded counties (#2449)', () => {
  const base = { ready: true, countiesHaveSides: false, nationalSide: false }
  it('never falls to town dots, or to the one-shape state, when no county has a side', () => {
    expect(drilledMode({ ...base, compare: 'officials' })).toBe('counties')
    expect(drilledMode({ ...base, nationalSide: true, compare: 'officials' })).toBe('counties')
    expect(keepsCountyShading('officials')).toBe(true)
  })
  it('the other compares keep their old fallbacks, and loading waits', () => {
    expect(drilledMode({ ...base, compare: 'public' })).toBe('meetings')
    expect(drilledMode({ ...base, nationalSide: true, compare: 'public' })).toBe('state')
    expect(drilledMode({ ...base, countiesHaveSides: true, compare: 'public' })).toBe('counties')
    expect(drilledMode({ ...base, ready: false, compare: 'officials' })).toBe('loading')
    expect(keepsCountyShading('public')).toBe(false)
  })
  it('officials with nothing validated: counties with meetings are the grey', () => {
    const fills = countyFills(['a', 'b'], new Map(), false, new Map([['a', 2]]))
    expect(fills.get('a')!.colour).toBe(NEITHER_COLOR)
    expect(fills.get('b')!.colour).toBe(NEITHER_COLOR)
  })
})

describe('a state leans the same way on the national and the drilled map (#2458)', () => {
  const v4 = (f: number, a: number, split: number, neutral: 'exclude' | 'include') =>
    topicStanceForMap(
      { topic_id: 1, reading: 'v4', available: true, by_state: [{ state_code: 'WI', state: 'Wisconsin', meetings: 200, lean_meetings: f + a + split, public_for_meetings: f, public_against_meetings: a, no_side_meetings: split, silent_meetings: 0, disagreement_meetings: 0, publishable: true }] } as TopicStanceMap,
      'public',
      { compare: 'all', neutral },
    )![0]!
  const nationalFor = (st: ReturnType<typeof v4>) => (st.readingSquares ? bandSides(st.readingSquares, 40) : st.readingFill ? new Array(40).fill(st.readingFill) : bandSides(st, 40)).filter((x) => x === 'for').length
  const drilled = (st: ReturnType<typeof v4>, restrict = false) => solidColour(stateSlotColours({ st, meetings: 200, maxMeetings: 200, hasStance: true, byMeetings: true, restrict }), restrict)
  const forC = readingColor('for', false, false)

  it('reproduces the owner report: squares read for, the 40-slot mode of a 22 for / 18 against state is plum', () => {
    const st = v4(22, 18, 0, 'exclude')
    expect(nationalFor(st)).toBeGreaterThan(20)
    expect(drilled(st)).toBe(BOX_COLORS.neutral)
    expect(stateLean(st, { neutral: 'exclude' })).toBe('neither')
  })

  it('a Wisconsin-like state (a few for, many no side, none against) reads for with neutral excluded, drilled in the for colour', () => {
    const st = v4(3, 0, 2, 'exclude')
    expect(stateLean(st, { neutral: 'exclude' })).toBe('for')
    expect(leanColour(stateLean(st, { neutral: 'exclude' }), false)).toBe(forC)
    const sp = { state_code: 'WI', meetings: 200, speakers_for: 3, speakers_against: 0, speakers_neutral: 100, speakers_question: 0 }
    expect(stateLean(sp, { neutral: 'exclude' })).toBe('for')
    expect(stateLean(sp, { neutral: 'include' })).toBe('neither')
  })

  it('neutral never wins while excluded; a mixed state is neither; no meetings is none', () => {
    expect(stateLean(v4(12, 0, 60, 'exclude'), { neutral: 'exclude' })).toBe('neither')
    expect(stateLean(v4(20, 20, 0, 'exclude'), { neutral: 'exclude' })).toBe('neither')
    expect(stateLean(v4(10, 30, 0, 'exclude'), { neutral: 'exclude' })).toBe('against')
    expect(stateLean(undefined, { meetings: 0 })).toBe('none')
    expect(stateLean(undefined, { meetings: 5 })).toBe('neither')
  })

  it('keeps the national polarity: a restrict question draws for red and against teal, from the same lean', () => {
    expect(leanColour('for', true)).toBe(readingColor('for', false, true))
    expect(leanColour('against', true)).toBe(readingColor('against', false, true))
    expect(leanColour('for', true)).not.toBe(leanColour('for', false))
    expect(leanColour('neither', true)).toBe(NEITHER_COLOR)
    expect(leanColour('none', false)).toBe(COUNTY_LIGHT)
  })
})

describe('sideRows (#2515)', () => {
  const area = (o: Partial<TopicAreaReading>): TopicAreaReading => ({
    area_level: 'county' as const, area_id: '01071', axis: 'x', meetings_read: 10, meetings_enough_evidence: 8,
    for_meetings: 0, against_meetings: 0, split_meetings: 0, silent_meetings: 0, publishable: true, ...o,
  })
  it('gives the public and the officials their own real counts', () => {
    expect(sideRows(area({ against_meetings: 1 }), area({ for_meetings: 2, against_meetings: 1 }))).toEqual([
      { who: 'Public', read: true, against: 1, for: 0 },
      { who: 'Officials', read: true, against: 1, for: 2 },
    ])
  })
  it('says a side with no reading is not read, never zero', () => {
    expect(sideRows(null, area({ meetings_read: 0 }))).toEqual([
      { who: 'Public', read: false, against: 0, for: 0 },
      { who: 'Officials', read: false, against: 0, for: 0 },
    ])
  })
  it('uses the map colours for against and for', () => {
    expect(SIDE_ROW_COLORS.against).toBe(readingColor('against'))
    expect(SIDE_ROW_COLORS.for).toBe(readingColor('for'))
  })
})

describe('drilledCountyFill (#2533)', () => {
  it('draws every county in the loading slate until the readings answer, never a reading colour', () => {
    expect(drilledCountyFill('loading', BOX_COLORS.against)).toBe(COUNTY_LOADING)
    expect(drilledCountyFill('loading', undefined)).toBe(COUNTY_LOADING)
    expect(COUNTY_LOADING).not.toBe(NEITHER_COLOR)
  })
  it('uses the county\'s own fill once the readings are in', () => {
    expect(drilledCountyFill('counties', BOX_COLORS.against)).toBe(BOX_COLORS.against)
    expect(drilledCountyFill('state', undefined)).toBe(COUNTY_LIGHT)
  })
})

describe('stateSlotColours one grey (#2635)', () => {
  it('draws a state with meetings and no reading in the key\'s Unknown grey, whatever its meeting count', () => {
    const few = stateSlotColours({ st: undefined, meetings: 1, maxMeetings: 500, hasStance: true, byMeetings: true, restrict: false })
    const many = stateSlotColours({ st: undefined, meetings: 500, maxMeetings: 500, hasStance: true, byMeetings: true, restrict: false })
    expect(new Set([...few, ...many])).toEqual(new Set([BOX_COLORS.meetings]))
  })
})

describe('counties and states shade by real meetings (#2916)', () => {
  it('leaves a region with no meetings plain, and runs light to dark with its count', () => {
    expect(meetingsShade(0, 40)).toBe(MEETINGS_NONE)
    expect(meetingsShade(null, 40)).toBe(MEETINGS_NONE)
    expect(meetingsShade(5, 0)).toBe(MEETINGS_NONE)
    expect(meetingsShade(1, 100)).toBe(MEETINGS_RAMP[0])
    expect(meetingsShade(100, 100)).toBe(MEETINGS_RAMP[MEETINGS_RAMP.length - 1])
    const steps = [1, 5, 20, 50, 100].map((n) => MEETINGS_RAMP.indexOf(meetingsShade(n, 100)))
    expect(steps).toEqual([...steps].sort((a, b) => a - b))
    expect(new Set(steps).size).toBeGreaterThan(2)
  })
  it('the key names the ramp with the real top count, from the same constant, and the plain base', () => {
    const [ramp, none] = meetingsKey('license plate readers', 12)
    expect(ramp.shape).toBe('ramp')
    expect(ramp.ramp).toBe(MEETINGS_RAMP)
    expect(ramp.label).toBe('Meetings on license plate readers: 1 to 12')
    expect(meetingsKey('data centers', 12)[0]!.label).toBe('Meetings whose records mention data centers: 1 to 12')
    expect(none.color).toBe(MEETINGS_NONE)
  })
})

describe('the card carries no public or officials reading (#3068)', () => {
  it('the Public and Officials rows (Jev readings, retired #3043) are gone from the card', () => {
    const src = readFileSync(join(__dirname, 'HomeShapeMap.tsx'), 'utf8')
    expect(src).not.toContain('data-callout-sides')
    expect(src).not.toContain('not read yet</dd>')
  })
  it('whenever the rows are drawn the card is the rows alone, on a phone and over the map too', () => {
    const src = readFileSync(join(__dirname, 'HomeShapeMap.tsx'), 'utf8')
    const card = src.slice(src.indexOf('const calloutNode = callout'), src.indexOf('return (', src.indexOf('const calloutNode = callout')))
    expect(card).toContain('{kpisShown ? (')
    expect(card).not.toContain('calloutInColumn && kpisShown')
    // the reading is only the fallback when there are no rows (#2885: that fallback draws no rank bars)
    expect(card.indexOf('{readingNode}')).toBeGreaterThan(card.indexOf('{kpisShown ? ('))
    expect(card).not.toContain('stripNode')
    expect(card).not.toContain('RankStrip')
  })
})

describe('home rank bars and the phone tap line (#2885)', () => {
  const src = readFileSync(join(__dirname, 'HomeShapeMap.tsx'), 'utf8')

  it('keeps the rank words and does not draw a bar per state or county', () => {
    expect(src).toContain('data-callout-rank')
    expect(src).not.toContain('RankStrip')
    expect(src).not.toContain('data-callout-strip')
    expect(src).not.toContain('data-rank-strip')
  })

  it('does not paint the phone tap line between the colour key and how to read this map', () => {
    expect(src).not.toContain('Tap a county to see its numbers.')
    expect(src).not.toContain('Tap a state to fly into its counties.')
    expect(src).toContain('How to read this map')
  })

  it('still draws the numbers card rows when they are passed', () => {
    expect(src).toContain('data-callout-columns')
    expect(src).toContain('{kpisShown}')
  })
})

describe('hovering a county never fades the others (#2957)', () => {
  it('the county paths carry no hover-dependent opacity', () => {
    const src = readFileSync(join(__dirname, 'HomeShapeMap.tsx'), 'utf8')
    const countyPath = src.slice(src.indexOf('{countyFeats.map((f) => ('), src.indexOf('onClick={() => pick(\'county\', f.id)}'))
    expect(countyPath).toContain('data-group={f.id}')
    expect(countyPath).not.toMatch(/opacity=\{hover/)
  })
})

// #2952: a few sided counties never hide the rest: with sides drawn, a county with no side shades by its meetings.
describe('counties with no side shade by meetings (#2952)', () => {
  it('shades by meetings, plain with none', () => {
    expect(noSideCountyFill(38, 38)).toBe(NO_SIDE_RAMP[NO_SIDE_RAMP.length - 1])
    expect(noSideCountyFill(1, 38)).toBe(NO_SIDE_RAMP[0])
    // never the stance teal or red
    for (const c of NO_SIDE_RAMP) expect([readingColor('for', false, false), readingColor('against', false, false), ...MEETINGS_RAMP]).not.toContain(c)
    expect(noSideCountyFill(0, 38)).toBe(MEETINGS_NONE)
    expect(noSideCountyFill(undefined, 38)).toBe(MEETINGS_NONE)
  })
  it('names the ramp with the real range, and draws no row without meetings', () => {
    expect(meetingsNoSideKey('data centers', 38)).toEqual([expect.objectContaining({ label: 'Meetings on data centers, no clear side: 1 to 38', ramp: NO_SIDE_RAMP })])
    expect(meetingsNoSideKey('data centers', 0)).toEqual([])
  })
  it('a county with a reading where no side leads counts as sideless; for and against do not', () => {
    expect(isSideless(undefined)).toBe(true)
    expect(isSideless({ own: false, colour: NEITHER_COLOR })).toBe(true)
    expect(isSideless({ own: true, colour: NEITHER_COLOR })).toBe(true)
    expect(isSideless({ own: true, colour: readingColor('for', false, false) })).toBe(false)
  })
  it('the key swaps the grey Unknown row for the ramp, only when the ramp is drawn', () => {
    const split = { key: [{ key: 'for', label: 'For', color: 'g' }, { key: 'unknown', label: 'Unknown', color: 'x' }], reading: [{ key: 'unknown', label: 'Unknown', color: 'x' }] } as never
    const out = withNoSideMeetings(split, meetingsNoSideKey('data centers', 5))
    expect(out.key.map((i) => i.key)).toEqual(['for', 'meetings-ramp'])
    expect(out.reading).toEqual([])
    expect(withNoSideMeetings(split, [])).toBe(split)
  })
})

// #3202 (owner, 11 Dec 2026): the meetings ramps shade by the share of recorded meetings on the topic, never the raw count.
describe('the meetings ramp shades by the share of recorded meetings (#3202)', () => {
  it('computes the share from real counts, and holds the floor', () => {
    expect(areaShare(31, 246)).toEqual({ topic: 31, recorded: 246, share: 31 / 246, case: 'share' })
    // fewer than 20 recorded meetings: not compared
    expect(areaShare(2, 10)).toMatchObject({ share: null, case: 'few_recorded' })
    // fewer than 3 meetings on the topic: not compared
    expect(areaShare(2, 70)).toMatchObject({ share: null, case: 'few_topic' })
    expect(areaShare(0, 116)).toMatchObject({ share: null, case: 'few_topic' })
    expect(areaShare(3, 20)).toMatchObject({ case: 'share' })
    // no denominator served: never a share
    expect(areaShare(12, null)).toMatchObject({ share: null, case: 'unknown' })
    expect(areaShare(0, 0)).toMatchObject({ case: 'none' })
    expect(sharesServed([areaShare(12, null)])).toBe(false)
    expect(sharesServed([areaShare(12, null), areaShare(3, 40)])).toBe(true)
  })
  it('a big county with a small share is lighter than a small county with a large one', () => {
    // AL jobs and workforce: Jefferson 104 of 1,589 (6.5%), Madison 31 of 246 (12.6%), Escambia 4 of 328 (1.2%)
    const all = [areaShare(104, 1589), areaShare(31, 246), areaShare(4, 328)]
    const scale = shareScale(all)
    expect(shareFill(all[1], scale)).toBe(NO_SIDE_RAMP[NO_SIDE_RAMP.length - 1])
    expect(shareFill(all[2], scale)).toBe(NO_SIDE_RAMP[0])
    expect(NO_SIDE_RAMP.indexOf(shareFill(all[0], scale))).toBeLessThan(NO_SIDE_RAMP.length - 1)
    // below the floor: plain
    expect(shareFill(areaShare(2, 70), scale)).toBe(MEETINGS_NONE)
    expect(shareFill(undefined, scale)).toBe(MEETINGS_NONE)
    expect(shareFill(areaShare(31, 246), null)).toBe(MEETINGS_NONE)
    expect(shareFill(areaShare(5, 50), shareScale([areaShare(5, 50)]), MEETINGS_RAMP)).toBe(MEETINGS_RAMP[Math.floor(MEETINGS_RAMP.length / 2)])
  })
  it('the legend is short and plain: no numbers, no measure', () => {
    const [ramp, plain] = shareKey('jobs', { plain: true })
    expect(ramp.label).toBe('Share of meetings on jobs: lower → higher')
    expect(ramp.ramp).toBe(NO_SIDE_RAMP)
    expect(ramp.label).not.toMatch(/\d/)
    expect(plain).toBe(SHARE_PLAIN_KEY)
    expect(plain.label).toBe('Too few meetings to compare')
    expect(shareKey('jobs')).toHaveLength(1)
  })
  it('the hover keeps the raw counts, and says plainly why a place is plain', () => {
    expect(shareLine(areaShare(31, 246), 'jobs')).toBe('31 of 246 meetings we recorded were on jobs (13%).')
    expect(shareLine(areaShare(99, 1307), 'jobs')).toBe('99 of 1,307 meetings we recorded were on jobs (7.6%).')
    expect(shareLine(areaShare(2, 10), 'jobs')).toBe('2 meetings on jobs; too few recorded meetings here (10) to compare.')
    expect(shareLine(areaShare(0, 12), 'jobs')).toBe('Too few recorded meetings here (12) to compare.')
    expect(shareLine(areaShare(1, 168), 'jobs')).toBe('1 of 168 meetings we recorded were on jobs: too few to compare.')
    expect(sharePct(0.046)).toBe('4.6%')
  })
  it('the ⓘ says the measure, the floor, the years and the place\'s counts, in one sentence', () => {
    const b = shareBasis('jobs', { place: 'Alabama', topic: 479, recorded: 10388 })
    expect(b).toContain('shaded by the share of all the meetings we recorded there, every year we have, that mentioned jobs')
    expect(b).toContain('(in Alabama, 479 of 10,388, or 4.6%)')
    expect(b).toContain('fewer than 20 recorded meetings or 3 on jobs, too few to compare')
    expect(b.split(/(?<=[.!?])\s+/)).toHaveLength(1)
    expect(shareBasis('jobs')).not.toContain('(in ')
  })
  it('the ⓘ never gives a percentage below the floor, and says when the map is a count', () => {
    const b = shareBasis('jobs', { place: 'Shelby County', topic: 2, recorded: 70 })
    expect(b).toContain('(in Shelby County, 2 of 70, too few to compare)')
    expect(b).not.toMatch(/%/)
    const c = shareBasis('jobs', { counted: true })
    expect(c).toContain('shaded by how many meetings mentioned jobs')
    expect(c).not.toContain('share')
  })
  it('county shares sum the same governments for numerator and denominator', () => {
    const rec = [
      { jurisdiction_id: 'a', jurisdiction_type: 'county', geoid: '01089', latitude: null, longitude: null, meetings: 10, recorded_meetings: 100 },
      { jurisdiction_id: 'b', jurisdiction_type: 'city', geoid: 'x', county_geoid: '01089', latitude: null, longitude: null, meetings: 0, recorded_meetings: 60 },
      { jurisdiction_id: 'c', jurisdiction_type: 'city', geoid: 'y', county_geoid: '01001', latitude: null, longitude: null, meetings: 1, recorded_meetings: 5 },
    ]
    const out = recordedCountyShares(rec, new Set(['01089', '01001']), () => null, () => null)!
    expect(out.get('01089')).toMatchObject({ topic: 10, recorded: 160, case: 'share' })
    expect(out.get('01001')).toMatchObject({ case: 'few_recorded' })
    expect(recordedCountyShares(null, new Set(), () => null, () => null)).toBeNull()
  })
})

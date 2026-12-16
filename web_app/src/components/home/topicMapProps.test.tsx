import { describe, expect, it, vi } from 'vitest'
import { isValidElement } from 'react'
import { buildTopicMapProps, type TopicMapInput } from './topicMapProps'

const base = (over: Partial<TopicMapInput> = {}): TopicMapInput => ({
  slug: 'jobs-and-workforce',
  subject: 'jobs and workforce',
  mapState: null,
  highlight: null,
  scopeCity: null,
  byState: [{ state_code: 'AL', state: 'Alabama', meetings: 1126 }],
  quotes: new Map(),
  cardSlot: null,
  href: (c) => `/stories/jobs-and-workforce?state=${c}&screen=overview`,
  strongVerbNote: null,
  ...over,
})
const reading = {
  positionReading: null, side: 'public', compare: 'all', choice: { neutral: 'exclude' }, officialsValidated: true, divergence: null, propositionParam: undefined, compareControl: null, readingNotes: null, stance: [], stanceQ: { isLoading: false },
} as unknown as NonNullable<TopicMapInput['reading']>

describe('one props builder for every home topic map (#2717)', () => {
  it('a topic that is not data centers drills the same way: the numbers rows, the hover card in the slot, the prefetch', () => {
    const onDrillStart = vi.fn()
    const { squares, shape } = buildTopicMapProps(base({ mapState: 'AL', reading, onDrillStart }))
    expect(isValidElement(shape.kpis)).toBe(true)
    expect(shape.calloutInSlot).toBe(true)
    expect(shape.subject).toBe('jobs and workforce')
    expect(shape.byState).toEqual(squares.byState)
    squares.onDrillStart?.('AL')
    expect(onDrillStart).toHaveBeenCalledWith('AL')
  })
  it('the national level has no rows and no callout in the slot', () => {
    const { shape } = buildTopicMapProps(base({ reading }))
    expect(shape.kpis).toBeUndefined()
    expect(shape.calloutInSlot).toBe(false)
  })
  it('a topic with no reading is grey by meetings (public side, all, neutral excluded), never invented shades', () => {
    const { shape } = buildTopicMapProps(base({ mapState: 'AL' }))
    expect(shape.side).toBe('public')
    expect(shape.compare).toBe('all')
    expect(shape.neutral).toBe('exclude')
    expect(shape.officialsValidated).toBe(false)
    expect(shape.stance).toBeUndefined()
    expect(isValidElement(shape.kpis)).toBe(true)
  })
  it('with a reading the shape takes its side, compare and neutral choice', () => {
    const { shape } = buildTopicMapProps(base({ mapState: 'AL', reading: { ...reading, side: 'officials', compare: 'divergence' } as never }))
    expect(shape.side).toBe('officials')
    expect(shape.compare).toBe('divergence')
  })
  it('every card passes the same set of props, with or without a reading', () => {
    const withR = buildTopicMapProps(base({ mapState: 'AL', reading }))
    const without = buildTopicMapProps(base({ mapState: 'AL' }))
    expect(Object.keys(without.shape).sort()).toEqual(Object.keys(withR.shape).sort())
    expect(Object.keys(without.squares).sort()).toEqual(Object.keys(withR.squares).sort())
  })
  it('only data centers show the sites layer, only plate readers the cameras', () => {
    expect(buildTopicMapProps(base({ slug: 'data-centers' })).shape.siteLayer).toBe(true)
    expect(buildTopicMapProps(base()).shape.siteLayer).toBe(false)
    expect(buildTopicMapProps(base({ slug: 'license-plate-readers' })).shape.cameraLayer).toBe(true)
    expect(buildTopicMapProps(base()).shape.cameraLayer).toBe(false)
  })
  it('homelessness-and-shelters shows shelterLayer; jobs-and-workforce shows jobLayer (#3478)', () => {
    // The home map for these two topics must offer a Locations switch (AGENTS.md "One thing at a time").
    expect(buildTopicMapProps(base({ slug: 'homelessness-and-shelters' })).shape.shelterLayer).toBe(true)
    expect(buildTopicMapProps(base({ slug: 'homelessness-and-shelters' })).squares.shelterLayer).toBe(true)
    expect(buildTopicMapProps(base({ slug: 'jobs-and-workforce' })).shape.jobLayer).toBe(true)
    expect(buildTopicMapProps(base({ slug: 'jobs-and-workforce' })).squares.jobLayer).toBe(true)
    // Other topics must not show either layer.
    expect(buildTopicMapProps(base({ slug: 'data-centers' })).shape.shelterLayer).toBe(false)
    expect(buildTopicMapProps(base({ slug: 'data-centers' })).shape.jobLayer).toBe(false)
    expect(buildTopicMapProps(base({ slug: 'traffic-safety' })).shape.shelterLayer).toBe(false)
    expect(buildTopicMapProps(base({ slug: 'traffic-safety' })).shape.jobLayer).toBe(false)
  })
})

describe('the map counts and the rows sit in the left panel, national and drilled alike (#3107)', () => {
  it('both maps get the left panel slot for their counts', () => {
    const slot = {} as HTMLElement
    for (const mapState of [null, 'AL']) {
      const { squares, shape } = buildTopicMapProps(base({ mapState, kpiSlot: slot }))
      expect(squares.kpiSlot).toBe(slot)
      expect(shape.kpiSlot).toBe(slot)
    }
  })
  it('the drilled rows are the compact three-across rows the national panel uses', () => {
    const { shape } = buildTopicMapProps(base({ mapState: 'AL' }))
    expect(isValidElement(shape.kpis) && (shape.kpis.props as { layout?: string }).layout).toBe('grid')
  })
})

describe('the Compare layers in reads mode (#3195)', () => {
  const reads = (over: Partial<NonNullable<TopicMapInput['reads']>> = {}) =>
    ({
      stance: undefined,
      loading: false,
      positionReading: { notChecked: false, divergence: null, neutral: 'exclude', question: null, proposition: null, colourWords: null },
      control: 'national controls',
      shape: { data: null, subject: 'data centers', menu: 'menus', layer: 'votes' },
      question: 'all',
      sides: () => null,
      layer: 'votes',
      paint: { layer: 'votes', fills: new Map([['AL', '#B07A12']]), legend: [], line: () => '', headline: () => '', basis: () => '', kpi: () => ({}) },
      survey: null,
      surveyControl: 'compare only',
      ...over,
    }) as unknown as NonNullable<TopicMapInput['reads']>
  it('the national squares take the layer paint; the shape keeps the menus', () => {
    const { squares, shape } = buildTopicMapProps(base({ slug: 'data-centers', reads: reads() }))
    expect(squares.layerPaint?.fills.get('AL')).toBe('#B07A12')
    expect(squares.compareControl).toBe('national controls')
    expect(squares.readsMode).toBe(true)
    expect(shape.compareControl).toBe('menus')
    expect(shape.reads?.layer).toBe('votes')
  })
  it('Survey takes the map with the Compare menu alone, out of reads mode', () => {
    const survey = { measure: { measure_id: 'm' }, areas: [] } as never
    const { squares, shape } = buildTopicMapProps(base({ reads: reads({ survey, layer: 'survey', paint: null }) }))
    expect(squares.survey).toBe(survey)
    expect(shape.survey).toBe(survey)
    expect(squares.compareControl).toBe('compare only')
    expect(shape.compareControl).toBe('compare only')
    expect(squares.readsMode).toBe(false)
    expect(squares.layerPaint).toBeNull()
  })
})

describe('the drilled map never waits on the national read (#3408)', () => {
  it("the shape takes the drilled state's own rows and loading; the squares keep the national ones", () => {
    const national = [{ state_code: 'GA' }]
    const drilled = [{ state_code: 'AL' }]
    const reads = {
      stance: national,
      loading: true,
      shapeStance: drilled,
      shapeLoading: false,
      positionReading: { notChecked: false, divergence: null, neutral: 'exclude', question: null, proposition: null, colourWords: null },
      control: null,
      shape: { data: null, subject: 'data centers', menu: null, layer: 'public' },
      question: 'data-centers.p2-siting',
      sides: () => null,
      layer: 'public',
      paint: null,
      survey: null,
      surveyControl: null,
    } as unknown as NonNullable<TopicMapInput['reads']>
    const { squares, shape } = buildTopicMapProps(base({ slug: 'data-centers', mapState: 'AL', reads }))
    expect(shape.stance).toBe(drilled)
    expect(shape.stanceLoading).toBe(false)
    expect(squares.stance).toBe(national)
    expect(squares.stanceLoading).toBe(true)
  })
})

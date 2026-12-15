import { renderToStaticMarkup } from 'react-dom/server'
import { createRef } from 'react'
import { describe, expect, it } from 'vitest'
import SideReasons from './SideReasons'
import SidesKpiRow from './SidesKpiRow'
import MapQuoteControls from './MapQuoteControls'
import { REASONS_SHOWN, reasonHref, sideReasonsView, type ReadReason, type ReasonsData } from './sideReasons'
import { sidesKpi } from './questionReads'
import { BOX_COLORS, STANCE_GREEN } from './storyColors'

// #3566: "Why people were against / for". Rows are test stand-ins shaped like the API, not warehouse figures.
const Q = 'license-plate-readers.q-cameras'
const r = (side: 'for' | 'against', slug: string, speakers: number, extra: Partial<ReadReason> = {}): ReadReason => ({
  side,
  voice: 'resident',
  reason_id: `${Q}:${side}:${slug}`,
  label: slug.replace(/-/g, ' '),
  speakers,
  meetings: 1,
  quote: `${slug} quote words here`,
  speaker_display: 'Jane D.',
  video_id: 'vid1',
  start_seconds: 75,
  ...extra,
})

const data: ReasonsData = {
  reasons: [
    r('against', 'records-everyone', 8),
    r('against', 'no-oversight', 6),
    r('against', 'cost', 4),
    r('against', 'errors-bias', 3),
    r('against', 'data-sharing', 2),
    r('against', 'not-safer', 1),
    r('for', 'fights-crime', 1),
    r('for', 'site-suits-it', 2, { voice: 'applicant', speaker_display: 'John S.', label: 'This site suits it' }),
  ],
  no_reason_speakers: { for: 2, against: 4 },
  other_reason_speakers: { for: 0, against: 1 },
  reason_list_version: 1,
}

const view = (d: ReasonsData | null = data, comparable = true) =>
  sideReasonsView({ data: d, comparable, forColor: BOX_COLORS.for, againstColor: BOX_COLORS.against, speakersFor: 3, speakersAgainst: 25 })

describe('sideReasonsView', () => {
  it('shows the top 4 reasons per side, each with 2 or more people, against first', () => {
    const v = view()!
    expect(v.sides.map((s) => s.side)).toEqual(['against', 'for'])
    const against = v.sides[0]!
    expect(against.heading).toBe('Why people were against')
    expect(against.lines.map((l) => l.speakers)).toEqual([8, 6, 4, 3])
    expect(against.lines).toHaveLength(REASONS_SHOWN)
    expect(against.lines[0]).toMatchObject({ quote: 'records-everyone quote words here', speaker: 'Jane D.', href: '/meetings/video/vid1?t=75' })
  })

  it('puts the applicant on their own line, never as a resident, and says when no reason reached 2 people', () => {
    const forSide = view()!.sides[1]!
    expect(forSide.lines).toEqual([])
    expect(forSide.applicant.map((l) => l.label)).toEqual(['This site suits it'])
    expect(forSide.applicant[0]!.speaker).toBeNull()
    expect(forSide.empty).toBeNull()
    const thin = view({ ...data, reasons: [r('for', 'fights-crime', 1)] })!.sides[1]!
    expect(thin.empty).toBe('No reason was given by 2 or more people on this side.')
  })

  it('makes nothing up: no tags or All questions gives no block', () => {
    expect(view({ reasons: [], reason_list_version: null })).toBeNull()
    expect(view(null)).toBeNull()
    expect(view(data, false)).toBeNull()
  })

  it('puts the left-out counts and the list version behind the ⓘ', () => {
    const basis = view()!.basis
    expect(basis).toContain('list version 1')
    expect(basis).toContain('Against: 4 people gave no reason and 1 person gave one not on the list.')
    expect(basis).toContain('own line')
  })

  it('links to our meeting page only when there is a recording', () => {
    expect(reasonHref({ video_id: null, start_seconds: 5 })).toBeNull()
    expect(reasonHref({ video_id: 'abc', start_seconds: null })).toBe('/meetings/video/abc')
  })
})

describe('SideReasons', () => {
  it('renders plain counts, "First L.", the quote and a Watch video link', () => {
    const html = renderToStaticMarkup(<SideReasons view={view()} />)
    expect(html).toContain('Why people were against')
    expect(html).toContain('Why people were for')
    expect(html).toContain('records everyone')
    expect(html).toContain('8 people')
    expect(html).toContain('Jane D.')
    expect(html).toContain('href="/meetings/video/vid1?t=75"')
    expect(html).toContain('Watch video')
    expect(html).toContain('The applicant said: this site suits it')
    expect(html).not.toContain('John S.')
    expect(html).not.toContain('not safer') // 1 person: not shown
    expect(html).toContain(`data-swatch="${STANCE_GREEN}"`)
  })

  it('renders nothing without a view', () => {
    expect(renderToStaticMarkup(<SideReasons view={null} />)).toBe('')
  })
})

describe('the left card and the Divided popup', () => {
  it('the sides row carries the block for its own place', () => {
    const kpi = sidesKpi({ place: 'Alabama', counts: { meetings_read: 9, public_for: 1, public_against: 8, public_speakers_for: 3, public_speakers_against: 25 }, comparable: true, restrict: false, reasons: data })
    expect(kpi!.reasons!.sides[0]!.lines).toHaveLength(4)
    const html = renderToStaticMarkup(<SidesKpiRow sides={kpi} />)
    expect(html).toContain('data-side-reasons')
    const unread = sidesKpi({ place: 'Texas', counts: { meetings_read: 0 }, comparable: true, restrict: false, reasons: data })
    expect(unread!.reasons).toBeNull()
  })

  it('the meeting popup shows the block under the meeting card', () => {
    const html = renderToStaticMarkup(
      <MapQuoteControls
        wrapRef={createRef()}
        anchor={{ x: 10, y: 10 }}
        step={0}
        total={1}
        onStep={() => {}}
        sound={false}
        onSound={() => {}}
        showSound={false}
        placeName="Madison County"
        onHold={() => {}}
        meeting={{ card: <p>card</p>, links: { summary: null, transcript: null, watch: null } }}
        extra={<SideReasons view={view()} compact />}
      />,
    )
    expect(html).toContain('data-map-meeting-reasons')
    expect(html).toContain('Why people were against')
  })
})

describe('meaningful red and green (owner, 2026-12-14)', () => {
  it('for is a real green, apart from the house teal accent', () => {
    expect(BOX_COLORS.for).toBe(STANCE_GREEN)
    expect(BOX_COLORS.for.toLowerCase()).not.toBe('#0f766e')
    const [rr, gg, bb] = [1, 3, 5].map((i) => parseInt(STANCE_GREEN.slice(i, i + 2), 16))
    expect(gg).toBeGreaterThan(rr! + 60)
    expect(gg).toBeGreaterThan(bb! + 40)
  })
})

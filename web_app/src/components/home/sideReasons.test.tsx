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
  people_count: speakers,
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
    r('for', 'site-suits-it', 1, { voice: 'applicant', speaker_display: 'John S.', label: 'This site suits it' }),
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
    expect(against.heading).toBe('Against')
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

  it('keeps officials strictly separate from residents and applicants and splits votes from general discussion (#5982)', () => {
    const withSplit: ReasonsData = {
      ...data,
      reasons: [
        r('against', 'records-everyone', 4, { decision_context: 'vote', label: 'Vote privacy concern' }),
        r('against', 'cost', 1, { decision_context: 'vote', voice: 'official', speaker_display: 'Mayor Smith', label: 'Too expensive for budget' }),
        r('for', 'fights-crime', 3, { decision_context: 'discussion', label: 'Discussion safety point' }),
        r('for', 'site-suits-it', 1, { decision_context: 'discussion', voice: 'applicant', speaker_display: 'John S.', label: 'General applicant point' }),
      ],
    }
    const v = sideReasonsView({
      data: withSplit,
      comparable: true,
      forColor: BOX_COLORS.for,
      againstColor: BOX_COLORS.against,
      speakersFor: 4,
      speakersAgainst: 5,
      question: 'keep license plate cameras',
    })!
    expect(v.sections.map((sec) => sec.context)).toEqual(['vote', 'discussion'])
    const voteAgainst = v.sections[0]!.sides[0]!
    expect(voteAgainst.lines.map((l) => l.label)).toEqual(['Vote privacy concern'])
    expect(voteAgainst.official.map((l) => l.label)).toEqual(['Too expensive for budget'])
    const discFor = v.sections[1]!.sides[1]!
    expect(discFor.lines.map((l) => l.label)).toEqual(['Discussion safety point'])
    expect(discFor.applicant.map((l) => l.label)).toEqual(['General applicant point'])
    const html = renderToStaticMarkup(<SideReasons view={v} />)
    expect(html).toContain('data-decision-context="vote"')
    expect(html).toContain('Reasons from votes (decisions)')
    expect(html).toContain('data-decision-context="discussion"')
    expect(html).toContain('Reasons from general discussion')
    expect(html).toContain('data-voice="official"')
    expect(html).toContain('>Official<')
    expect(html).toContain('Mayor Smith')
    expect(html).not.toContain('data-question-kind=')
    expect(html).not.toContain('Project / decision')
    expect(html).not.toContain('General topic question')
    expect(html).not.toContain('gave no reason.')
    const visible = html.replace(/<[^>]+>/g, ' ')
    expect(visible).not.toMatch(/\bframes?\b/i)

    // Single context renders only the non-empty section (no empty clutter).
    const voteOnly = sideReasonsView({
      data: { ...data, reasons: [r('against', 'records-everyone', 3, { decision_context: 'vote' })] },
      comparable: true,
      forColor: BOX_COLORS.for,
      againstColor: BOX_COLORS.against,
    })!
    expect(voteOnly.sections.map((sec) => sec.context)).toEqual(['vote'])
    const voteOnlyHtml = renderToStaticMarkup(<SideReasons view={voteOnly} />)
    expect(voteOnlyHtml).toContain('Reasons from votes (decisions)')
    expect(voteOnlyHtml).not.toContain('Reasons from general discussion')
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
    expect(basis).toContain('separate cards')
    expect(basis).toContain('fixed rule')
  })

  it('links to our meeting page only when there is a recording', () => {
    expect(reasonHref({ video_id: null, start_seconds: 5 })).toBeNull()
    expect(reasonHref({ video_id: 'abc', start_seconds: null })).toBe('/meetings/video/abc')
  })
})

describe('SideReasons', () => {
  it('renders the cards with "First L.", the quote and a Watch video link', () => {
    const html = renderToStaticMarkup(<SideReasons view={view()} />)
    expect(html).toContain('>Against<')
    expect(html).toContain('>For<')
    expect(html).toContain('records everyone')
    // a serving copy without people: the reason's one example quote stands in, as itself
    expect(html).toContain('Jane D. · and 7 others')
    expect(html).toContain('href="/meetings/video/vid1?t=75"')
    expect(html).toContain('Watch video')
    expect(html).toContain('This site suits it')
    expect(html).toContain('The applicant')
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
    expect(html).toContain('>Against<')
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


// #3595: For / Against cards (frame-analysis.md). Test stand-ins shaped like the API, not warehouse figures.
describe('For / Against cards', () => {
  const card = (extra: Partial<ReadReason> = {}) =>
    r('against', 'records-everyone', 5, {
      moral_evaluation: 'Tracking everyone who drives through town is wrong.',
      cause: 'The cameras keep a record of everyone, not just suspects.',
      everyday_frame: 'Privacy, rights and the law',
      people: [
        { display: 'Pat R.', role: 'resident', place: 'Tuscaloosa', quote: 'they track everyone who drives by', video_id: 'v9', start_seconds: 125 },
        { display: null, role: 'resident', place: 'Northport', quote: null, video_id: 'v8', start_seconds: null },
      ],
      ...extra,
    })
  const cards = (reasons: ReadReason[], more: Record<string, unknown> = {}) =>
    sideReasonsView({
      data: { reasons, no_reason_speakers: { for: 0, against: 3 }, other_reason_speakers: { for: 0, against: 0 }, reason_list_version: 1 },
      comparable: true,
      forColor: BOX_COLORS.for,
      againstColor: BOX_COLORS.against,
      ...more,
    })

  it('leads with the moral judgment, the cause under it, then who said it', () => {
    const line = cards([card()])!.sides[0]!.lines[0]!
    expect(line).toMatchObject({ text: 'Tracking everyone who drives through town is wrong.', isJudgment: true, cause: 'The cameras keep a record of everyone, not just suspects.', frame: 'Privacy, rights and the law' })
    expect(line.who).toBe('Pat R. · Tuscaloosa · and 4 others')
    expect(line.people.map((p) => p.name)).toEqual(['Pat R.', 'A resident'])
    expect(line.people[0]!.href).toBe('/meetings/video/v9?t=125')
    expect(line.people[1]!.href).toBe('/meetings/video/v8')
  })

  it('makes nothing up: no judgment served shows the reason list words, no cause shows none', () => {
    const line = cards([card({ moral_evaluation: null, cause: null })])!.sides[0]!.lines[0]!
    expect(line.text).toBe('records everyone')
    expect(line.isJudgment).toBe(false)
    expect(line.cause).toBeNull()
    const html = renderToStaticMarkup(<SideReasons view={cards([card({ moral_evaluation: null, cause: null })])} />)
    expect(html).not.toContain('data-reason-cause')
    expect(html).not.toContain('data-judgment')
  })

  it('links roster-confirmed officials and speaking businesses including local businesses (#6027)', () => {
    const v = cards([
      r('for', 'fights-crime', 3, {
        voice: 'official',
        moral_evaluation: 'Cameras help police respond.',
        people: [
          {
            display: 'Mayor Smith',
            role: 'official',
            place: 'Tuscaloosa',
            quote: 'They help us solve cases.',
            video_id: 'v1',
            start_seconds: 10,
            person_id: 'off-smith',
          },
          {
            display: 'Council Member Lee',
            role: 'official',
            place: 'Tuscaloosa',
            quote: 'Worth reviewing annually.',
            video_id: 'v2',
            start_seconds: 20,
            person_id: null,
          },
        ],
      }),
      r('for', 'site-suits-it', 1, {
        voice: 'applicant',
        moral_evaluation: 'System covers key intersections.',
        people: [
          {
            display: null,
            role: 'applicant',
            place: 'Tuscaloosa',
            quote: 'We deploy these statewide.',
            video_id: 'v3',
            start_seconds: 30,
            representing_organization: 'Flock Safety',
            representative_role: 'representative',
            master_org_id: 'org-flock',
          },
        ],
      }),
      r('against', 'cost', 2, {
        voice: 'resident',
        moral_evaluation: 'Hurts downtown shops.',
        people: [
          {
            display: 'Jane D.',
            role: 'resident',
            place: 'Tuscaloosa',
            quote: 'I own Joe’s Hardware.',
            video_id: 'v4',
            start_seconds: 40,
            representing_organization: "Joe's Hardware",
            representative_role: 'owner',
            master_org_id: null,
          },
          {
            display: 'Bob M.',
            role: 'resident',
            place: 'Tuscaloosa',
            quote: 'I represent Downtown Merchants.',
            video_id: 'v5',
            start_seconds: 50,
            representing_organization: 'Downtown Merchants',
            representative_role: 'representative',
            master_org_id: 'org-dm',
          },
        ],
      }),
    ])
    const html = renderToStaticMarkup(<SideReasons view={v} />)
    expect(html).toContain('href="/person/off-smith"')
    expect(html).toContain('Council Member Lee')
    expect(html).not.toContain('href="/person/null"')
    expect(html).toContain('href="/organizations/org-flock"')
    expect(html).toContain('Flock Safety')
    expect(html).not.toContain('The applicant')
    expect(html).toContain("Joe&#x27;s Hardware")
    expect(html).toContain(' (owner)')
    expect(html).toContain('href="/organizations/org-dm"')
    expect(html).toContain('Downtown Merchants')
    const visible = html.replace(/<[^>]+>/g, ' ')
    expect(visible).not.toMatch(/\bframes?\b/i)
  })

  it('renders red Against and green For headings, the problem and the question above, and the people behind the arrow', () => {
    const v = cards([card(), r('for', 'fights-crime', 2, { moral_evaluation: 'Catching people who commit crimes keeps us safe.', people: [] , quote: null })], {
      problem: 'Police want to solve more crimes, and license plate cameras record every car that passes.',
      question: 'keep the cameras',
    })
    const html = renderToStaticMarkup(<SideReasons view={v} />)
    expect(html).toContain('Police want to solve more crimes')
    expect(html).toContain('Keep the cameras?')
    expect(html).toContain(`data-swatch="${BOX_COLORS.against}"`)
    expect(html).toContain(`data-swatch="${STANCE_GREEN}"`)
    expect(html.indexOf('data-reasons-problem')).toBeLessThan(html.indexOf('data-reason-side="against"'))
    expect(html).toContain('Tracking everyone who drives through town is wrong.')
    expect(html).toContain('The cameras keep a record of everyone, not just suspects.')
    expect(html).toContain('<details')
    expect(html).toContain('Pat R. · Tuscaloosa · and 4 others')
    expect(html).toContain('they track everyone who drives by')
    expect(html).toContain('href="/meetings/video/v9?t=125"')
    // a card with no people served says how many, with no names made up
    expect(html).toContain('Catching people who commit crimes keeps us safe.')
    expect(html).toContain('>2 people<')
    expect(html).toContain('3 people gave no reason.')
  })

  it('shows no problem line when none is written, and no question line where the place shows it', () => {
    const html = renderToStaticMarkup(<SideReasons view={cards([card()])} />)
    expect(html).not.toContain('data-reasons-problem')
    expect(html).not.toContain('data-reasons-question')
  })

  it('the applicant has their own card and is never named', () => {
    const v = cards([card({ voice: 'applicant', speakers: 1, people_count: 1, people: [{ display: 'John S.', role: 'applicant', place: 'Tuscaloosa', quote: null, video_id: 'v1', start_seconds: 3 }] })])!
    const html = renderToStaticMarkup(<SideReasons view={v} />)
    expect(v.sides[0]!.applicant[0]!.who).toBe('The applicant · Tuscaloosa')
    expect(html).not.toContain('John S.')
  })
})

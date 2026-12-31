// @vitest-environment node
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import { NEUTRAL_LINE } from '../../utils/neutralLine'
import { ArgumentLeadersView } from './ArgumentLeadersPanel'
import { LeaderFrameProfileView } from './LeaderFrameProfileSection'
import QuestionFrameProfileView from './QuestionFrameProfile'

const wrap = (node: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{node}</MemoryRouter>)

describe('Leader frame analysis components (#5938)', () => {
  it('renders QuestionFrameProfile with everyday frame labels, Pro/Con counts, and NEUTRAL_LINE, and hides when empty', () => {
    const html = wrap(
      <QuestionFrameProfileView
        profile={{
          question_id: 'q1',
          canonical_text: 'Should towns fund new pools?',
          total_arguments: 3,
          total_places: 5,
          neutral_note: NEUTRAL_LINE,
          frames: [
            {
              frame_id: 'economic',
              frame_label: 'Economic',
              everyday_frame: 'Money and taxes',
              pro_arguments: 1,
              con_arguments: 2,
              pro_members: 4,
              con_members: 9,
              places_count: 5,
            },
          ],
        }}
      />,
    )
    expect(html).toContain('Money and taxes')
    expect(html).toContain('For: 4 snippets')
    expect(html).toContain('Against: 9 snippets')
    expect(html).toContain('5 places')
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).toContain('data-neutral-line=""')

    const empty = wrap(
      <QuestionFrameProfileView
        profile={{
          question_id: 'q2',
          canonical_text: 'Unmapped',
          total_arguments: 0,
          total_places: 0,
          neutral_note: NEUTRAL_LINE,
          frames: [],
        }}
      />,
    )
    expect(empty).toBe('')
  })

  it('renders ArgumentLeadersView with official links, excerpts, and same-frame cross-question links', () => {
    const html = wrap(
      <ArgumentLeadersView
        data={{
          argument_id: 'a1',
          question_id: 'q1',
          stance: 'con',
          label: 'High operating cost',
          summary: null,
          frame_id: 'economic',
          frame_label: 'Economic',
          everyday_frame: 'Money and taxes',
          neutral_note: NEUTRAL_LINE,
          leaders: [
            {
              person_id: 'off-kip',
              name: 'Kip Tyner',
              role: 'Council Member',
              heard: false,
              jurisdiction_name: 'Tuscaloosa',
              state_code: 'AL',
              source_id: 'd1',
              headline: 'Aquatic center',
              outcome_family: 'denied',
              occurred_at: '2026-04-01',
              verbatim_excerpt: 'Operating cost exceeds projected revenue.',
            },
          ],
          similar_arguments: [
            {
              question_id: 'q9',
              question_text: 'Should cities subsidize parking garages?',
              argument_id: 'a9',
              stance: 'con',
              label: 'Strains capital budget',
              frame_id: 'economic',
              frame_label: 'Economic',
              everyday_frame: 'Money and taxes',
              member_count: 7,
            },
          ],
        }}
      />,
    )
    expect(html).toContain('href="/person/off-kip"')
    expect(html).toContain('Kip Tyner')
    expect(html).toContain('Recorded point:')
    expect(html).toContain('Operating cost exceeds projected revenue.')
    expect(html).not.toContain('“Operating cost')
    expect(html).toContain('href="/policy-question/q9"')
    expect(html).toContain('Strains capital budget')
  })

  it('renders LeaderFrameProfileView with NEUTRAL_LINE, aggregate frames, and cross-jurisdiction peers, and hides when empty', () => {
    const html = wrap(
      <LeaderFrameProfileView
        profile={{
          person_id: 'off-kip',
          name: 'Kip Tyner',
          title: 'Council Member',
          jurisdiction: 'Tuscaloosa city',
          state_code: 'AL',
          neutral_note: NEUTRAL_LINE,
          frame_totals: [
            {
              frame_id: 'economic',
              frame_label: 'Economic',
              everyday_frame: 'Money and taxes',
              pro_count: 0,
              con_count: 2,
            },
          ],
          arguments: [
            {
              question_id: 'q1',
              question_text: 'Should cities fund new pools?',
              argument_id: 'a1',
              stance: 'con',
              label: 'High operating cost',
              frame_id: 'economic',
              frame_label: 'Economic',
              everyday_frame: 'Money and taxes',
              verbatim_excerpt: 'Operating cost exceeds projected revenue.',
              occurred_at: '2026-04-01',
              outcome_family: 'denied',
              headline: 'Aquatic center',
            },
          ],
          similar_leaders: [
            {
              person_id: 'off-ann',
              name: 'Ann Cole',
              role: 'Mayor',
              jurisdiction_name: 'Springfield',
              state_code: 'OH',
              question_id: 'q1',
              argument_id: 'a1',
              argument_label: 'High operating cost',
              stance: 'con',
              everyday_frame: 'Money and taxes',
              verbatim_excerpt: 'Yearly upkeep strains our general fund.',
            },
          ],
        }}
      />,
    )
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).toContain('data-neutral-line=""')
    expect(html).toContain('Officials in other places who raised this same point')
    expect(html).toContain('Money and taxes')
    expect(html).toContain('href="/person/off-ann"')
    expect(html).toContain('Ann Cole')
    expect(html).toContain('Ohio')

    const empty = wrap(
      <LeaderFrameProfileView
        profile={{
          person_id: 'off-new',
          name: 'Pat Sample',
          title: 'Council Member',
          jurisdiction: 'Nowhere',
          state_code: 'AL',
          neutral_note: NEUTRAL_LINE,
          frame_totals: [],
          arguments: [],
          similar_leaders: [],
        }}
      />,
    )
    expect(empty).toBe('')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import { DrillValue, KpiDrillSheet, drillSummary, figureDrill, isDrillable } from './KpiDrill'
import { drillKey, rowTotal, type DrillKind, type DrillPage } from '../../api/storyDrill'

// Test-only rows: nothing here is served by the app.
const noop = () => {}

function sheet(drill: DrillKind, pages: DrillPage[], scope = { stateCode: 'ZZ', city: null }) {
  const qc = new QueryClient()
  qc.setQueryData(drillKey(drill, scope), { pages, pageParams: pages.map((_, i) => i * 25) })
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter>
        <KpiDrillSheet id="s" drill={drill} title="Spoke against" scope={scope} scopeLabel="Testland" onClose={noop} />
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('KPI drill-down (#1288)', () => {
  it('only a count above 0 is tappable', () => {
    expect(isDrillable(3)).toBe(true)
    expect(isDrillable(0)).toBe(false)
    expect(isDrillable(null)).toBe(false)
    expect(isDrillable(undefined)).toBe(false)
    const plain = renderToStaticMarkup(
      <DrillValue drillable={false} label="spoke for" open={false} controls="x" onToggle={noop}>
        0
      </DrillValue>,
    )
    expect(plain).toBe('0')
    const btn = renderToStaticMarkup(
      <DrillValue label="spoke for" open={false} controls="x" onToggle={noop}>
        8
      </DrillValue>,
    )
    expect(btn).toContain('<button')
    expect(btn).toContain('aria-expanded="false"')
    expect(btn).toContain('>8<')
  })

  it('maps every figure to its own list', () => {
    expect(figureDrill('against')).toEqual({ kind: 'speakers', side: 'against' })
    expect(figureDrill('question')).toEqual({ kind: 'speakers', side: 'question' })
    expect(figureDrill('votes_for')).toEqual({ kind: 'votes', side: 'for' })
    expect(figureDrill('votes_against')).toEqual({ kind: 'votes', side: 'against' })
  })

  // #1676: the disagreement list has no moment on record, so it says its links open the whole meeting.
  it('says the disagreement list opens whole meetings, because the moment is not on record', () => {
    const page: DrillPage = { kind: 'disagreement', total: 3, items: [], available: true }
    expect(drillSummary({ kind: 'disagreement' }, page, 'Testland')).toBe(
      '3 meetings · Testland · each link opens the whole meeting; the moment is not on record',
    )
  })
  it('a vote tile counts votes; its list counts decisions', () => {
    const page: DrillPage = { kind: 'votes', total: 8, totalDecisions: 1, items: [], available: true }
    expect(rowTotal(page)).toBe(1)
    expect(drillSummary({ kind: 'votes', side: 'for' }, page, 'Testland')).toBe('8 votes for in 1 decision · Testland')
  })

  it('lists every speaker with the quote marked, "First L." and the moment link', () => {
    const drill: DrillKind = { kind: 'speakers', side: 'against' }
    const html = sheet(drill, [
      {
        kind: 'speakers',
        total: 2,
        available: true,
        items: [
          {
            public_comment_id: 'a',
            quote: 'No data center here.',
            quote_highlighted: 'No <mark>data center</mark> here.',
            speaker_display_name: 'Pat Q.',
            jurisdiction_name: 'Testville',
            state_code: 'ZZ',
            meeting_date: '2026-01-02',
            video_url: 'https://www.youtube.com/watch?v=abcdefghijk',
            jump_url: 'https://www.youtube.com/watch?v=abcdefghijk&t=9s',
            match_basis: 'own_words',
          },
          { public_comment_id: 'b', quote: 'Vote no.', quote_highlighted: 'Vote no.', match_basis: 'same_item', decision_headline: 'Rezoning' },
        ],
      },
    ])
    expect((html.match(/class="kpi-drill-row"/g) ?? []).length).toBe(2)
    expect(html).toContain('<mark')
    expect(html).toContain('Pat Q.')
    expect(html).toContain('Speaker not named')
    expect(html).toContain('/meetings/video/abcdefghijk?t=9')
    expect(html).toContain('2 speakers · Testland')
    expect(html).toContain('All 2 shown.')
    expect(html).not.toContain('dangerouslySetInnerHTML')
  })

  it('links each vote decision to its page', () => {
    const drill: DrillKind = { kind: 'votes', side: 'for' }
    const html = sheet(drill, [
      {
        kind: 'votes',
        total: 8,
        totalDecisions: 1,
        available: true,
        items: [{ data_center_decision_id: 'd1', headline: 'Zoning delayed', votes_for: 8, votes_against: 1, decision_url: '/decisions/d1' }],
      },
    ])
    expect(html).toContain('href="/decisions/d1"')
    expect(html).toContain('8 for, 1 against')
  })

  it('withholds a possible minor but still lists the row, and says why comments carry no words', () => {
    const drill: DrillKind = { kind: 'comments', filter: 'all' }
    const html = sheet(drill, [
      {
        kind: 'comments',
        total: 2,
        available: true,
        note: 'stored without their words',
        items: [
          { data_center_comment_id: 'x', speaker_display_name: 'Lee R.', jump_url: 'https://example.test/w?t=5s', concern_keys: ['water_use'], company_keys: [], possible_minor: false },
          { data_center_comment_id: 'y', possible_minor: true, withheld_reason: 'The speaker may be a minor', concern_keys: [], company_keys: [] },
        ],
      },
    ])
    expect((html.match(/kpi-drill-row/g) ?? []).length).toBe(2)
    expect(html).toContain('The speaker may be a minor')
    expect(html).toContain('stored without their words')
    expect(html).toContain('water use')
  })

  it('offers more until the list reaches the total', () => {
    const items = Array.from({ length: 25 }, (_, i) => ({ public_comment_id: `p${i}`, quote: 'q', quote_highlighted: 'q' }))
    const html = sheet({ kind: 'speakers', side: 'for' }, [{ kind: 'speakers', total: 30, available: true, items }])
    expect(html).toContain('Show more (25 of 30)')
  })
})

// #1292: the Overview's record counts open their lists; each list's total is its tile.
describe('Overview count drill-downs (#1292)', () => {
  it('names each record list in the summary from the API total', () => {
    const agendas: DrillPage = { kind: 'agendas', total: 2, items: [], available: true }
    expect(drillSummary({ kind: 'agendas' }, agendas, 'Testland')).toBe('2 agendas · Testland')
    const claims: DrillPage = { kind: 'claims', total: 1, items: [], available: true }
    expect(drillSummary({ kind: 'claims' }, claims, 'Testland')).toBe('1 jobs claim · Testland')
    const sites: DrillPage = { kind: 'sites', total: 30, items: [], available: true }
    expect(rowTotal(sites)).toBe(30)
    expect(drillSummary({ kind: 'sites' }, sites, 'Testland')).toBe('30 sites · Testland')
  })

  it('keys each record list apart from the others', () => {
    const scope = { stateCode: 'ZZ', city: null }
    expect(drillKey({ kind: 'sites' }, scope)).not.toEqual(drillKey({ kind: 'projects' }, scope))
    expect(drillKey({ kind: 'sites' }, scope)[1]).toBe('sites')
  })

  it('lists a jobs claim with its words, "First L." and the moment link', () => {
    const html = sheet({ kind: 'claims' }, [
      {
        kind: 'claims',
        total: 1,
        available: true,
        items: [
          {
            job_claim_id: 'c1',
            phase: 'operations',
            headcount_low: 40,
            headcount_high: 60,
            quote: 'It will bring jobs.',
            speaker_name: 'Pat Q.',
            event_meeting_id: 7,
            meeting_date: '2026-01-02',
            video_id: 'abcdefghijk',
            start_seconds: 90,
          },
        ],
      },
    ])
    expect(html).toContain('It will bring jobs.')
    expect(html).toContain('Pat Q.')
    expect(html).toContain('40–60 jobs')
    expect(html).toContain('/meetings/video/abcdefghijk?t=90')
    expect(html).toContain('All 1 shown.')
  })

  it('lists an agenda with its excerpt marked and a site with its source', () => {
    const agenda = sheet({ kind: 'agendas' }, [
      {
        kind: 'agendas',
        total: 1,
        available: true,
        items: [
          {
            data_center_agenda_item_id: 'a1',
            event_meeting_document_id: 'd1',
            jurisdiction_name: 'Testville',
            state_code: 'ZZ',
            doc_date: null,
            mentions_zoning_or_utility: true,
            evidence: 'Rezoning for a <mark>data center</mark>',
            is_upcoming: false,
            matches_local_concern: false,
          },
        ],
      },
    ])
    expect(agenda).toMatch(/<mark[^>]*>data center<\/mark>/)
    expect(agenda).toContain('date not on the agenda')
    const site = sheet({ kind: 'sites' }, [
      {
        kind: 'sites',
        total: 1,
        available: true,
        items: [
          {
            data_center_site_id: 's1',
            site_name: 'Test Campus',
            status: 'planned',
            is_listed: true,
            source_name: 'Epoch AI',
            source_url: 'https://example.org/s1',
            license: 'CC-BY',
            attribution: 'Epoch AI',
            source: 'epoch',
          },
        ],
      },
    ])
    expect(site).toContain('Test Campus')
    expect(site).toContain('planned')
    expect(site).toContain('href="https://example.org/s1"')
  })

  it('lists a meeting passage with its words marked and a link to the moment', () => {
    const page: DrillPage = {
      kind: 'passages',
      total: 1,
      available: true,
      items: [
        {
          data_center_meeting_mention_id: 'm1',
          evidence: 'We heard about the <mark>data center</mark> tonight',
          match_strength: 'data_center',
          passage_index: 0,
          jurisdiction_name: 'Testville',
          state_code: 'ZZ',
          meeting_date: '2026-03-04',
          meeting_title: 'Testville council',
          video_id: 'abcdefghijk',
          video_url: 'https://www.youtube.com/watch?v=abcdefghijk',
          jump_url: 'https://www.youtube.com/watch?v=abcdefghijk&t=75',
        },
      ],
    }
    expect(drillSummary({ kind: 'passages' }, page, 'Testland')).toBe('1 meeting passage · Testland')
    const html = sheet({ kind: 'passages' }, [page])
    expect(html).toMatch(/<mark[^>]*>data center<\/mark>/)
    expect(html).toContain('Testville council')
    expect(html).toContain('/meetings/video/abcdefghijk?t=75')
    expect(html).toContain('All 1 shown.')
  })

  it('says a list whose table is missing is not loaded, never 0', () => {
    const html = sheet({ kind: 'projects' }, [{ kind: 'projects', total: null, items: [], available: false }])
    expect(html).toContain('aren&#x27;t loaded in this database yet')
  })
})

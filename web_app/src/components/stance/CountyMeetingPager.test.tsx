import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it } from 'vitest'
import type { TopicPlaceMeeting, TopicPlaceMeetings } from '../../api/topics'
import CountyMeetingPager, { CountyMeetingPagerView } from './CountyMeetingPager'
import { readFileSync } from 'node:fs'
import { countyMeetingsSummary, pagerKeyStep, stepPage, wrapNext } from './countyPlaces'

// Test stand-ins shaped like the API's rows: nothing here is served by the app.
const meeting = (id: string, extra: Partial<TopicPlaceMeeting> = {}): TopicPlaceMeeting => ({
  meeting_id: id,
  jurisdiction_id: 'town_1',
  jurisdiction_name: 'Testville',
  meeting_date: '2026-05-07',
  meeting_title: `Council meeting ${id}`,
  url: `/meetings/${id}?t=120`,
  snippet: `talk about <mark>clinics</mark> in ${id}`,
  youtube_id: null,
  start_seconds: null,
  ...extra,
})

const view = (items: TopicPlaceMeeting[], page = 0, total = items.length, sides: { against: number; for: number } | null = null, extra: { placeName?: string; againVerb?: 'click' | 'tap' } = {}) =>
  renderToStaticMarkup(
    <CountyMeetingPagerView
      {...extra}
      stateCode="AL"
      countyName="Test County"
      subject="community health"
      sides={sides}
      state={{ kind: 'ok', total, items }}
      page={page}
      onPage={() => {}}
    />,
  )

describe('CountyMeetingPager (#2450)', () => {
  it('shows one meeting per page with its place, date, title, highlighted passage and page link', () => {
    const items = [meeting('m1', { youtube_id: '7VghnjHd_1w', start_seconds: 247 }), meeting('m2')]
    const first = view(items, 0)
    expect(first).toContain('Council meeting m1')
    expect(first).not.toContain('Council meeting m2')
    expect(first).toContain('Testville, AL')
    expect(first).toContain('May 7, 2026')
    expect(first).toMatch(/<mark[^>]*>clinics<\/mark><span> in m1/)
    expect(first).toContain('href="/meetings/m1?t=120"')
    expect(first).toContain('https://i.ytimg.com/vi/7VghnjHd_1w/hqdefault.jpg')
    // Play in place: the still image is a button, not a link away.
    expect(first).toContain('play the recording of the Testville, AL meeting here')
    expect(first.replace(/<!-- -->/g, '')).toContain('>1 of 2<')
    expect(first).toContain('aria-label="Previous meeting"')
    expect(first).toContain('aria-label="Next meeting"')

    const second = view(items, 1)
    expect(second).toContain('Council meeting m2')
    expect(second.replace(/<!-- -->/g, '')).toContain('>2 of 2<')
  })

  it('disables Previous on the first page and Next on the last', () => {
    const items = [meeting('m1'), meeting('m2'), meeting('m3')]
    expect(view(items, 0)).toMatch(/aria-label="Previous meeting" disabled=""/)
    expect(view(items, 0)).not.toMatch(/aria-label="Next meeting" disabled=""/)
    expect(view(items, 2)).toMatch(/aria-label="Next meeting" disabled=""/)
    // A page past the end (the list shrank) lands on the last meeting.
    expect(view(items, 9)).toContain('Council meeting m3')
  })

  it('pages by step and arrow key, clamped to the list', () => {
    expect(stepPage(0, 3, 1)).toBe(1)
    expect(stepPage(2, 3, 1)).toBe(2)
    expect(stepPage(0, 3, -1)).toBe(0)
    expect(pagerKeyStep('ArrowRight')).toBe(1)
    expect(pagerKeyStep('ArrowLeft')).toBe(-1)
    expect(pagerKeyStep('Enter')).toBeNull()
  })

  it('a single meeting has no arrows and no page count', () => {
    const html = view([meeting('m1')])
    expect(html).toContain('Council meeting m1')
    expect(html).not.toContain('Previous meeting')
    expect(html).not.toContain('Next meeting')
    expect(html).not.toContain('county-pager-pos')
  })

  it('shows no thumbnail without a YouTube id, and links an outside recording instead', () => {
    const html = view([meeting('m1', { url: 'https://example.gov/video/1' })])
    expect(html).not.toContain('<img')
    expect(html).not.toContain('i.ytimg.com')
    expect(html).toContain('href="https://example.gov/video/1"')
    expect(html).toContain('Open the recording')
  })

  it('summarises the real counts: meetings, sides only when given, and a cut list', () => {
    expect(countyMeetingsSummary('Test County', 14, 14, 'community health', { against: 3, for: 1 })).toBe(
      'Test County: 14 meetings on community health, 3 against · 1 for',
    )
    expect(countyMeetingsSummary('Test County', 1, 1, 'community health', null)).toBe('Test County: 1 meeting on community health')
    expect(countyMeetingsSummary('Test County', 5, 5, 'community health', { against: 0, for: 0 })).toBe('Test County: 5 meetings on community health')
    expect(countyMeetingsSummary('Test County', 40, 20, 'community health', { against: 2, for: 0 })).toBe(
      'Test County: 40 meetings on community health, 2 against (showing the newest 20)',
    )
    const html = view([meeting('m1'), meeting('m2')], 0, 14, { against: 3, for: 1 })
    expect(html).toContain('Test County: 14 meetings on community health, 3 against · 1 for (showing the newest 2)')
  })

  it('says loading, error and empty in words', () => {
    const base = { stateCode: 'AL', countyName: 'Test County', subject: 'community health', page: 0, onPage: () => {} }
    expect(renderToStaticMarkup(<CountyMeetingPagerView {...base} state={{ kind: 'loading' }} />)).toContain('Loading meetings in Test County')
    expect(renderToStaticMarkup(<CountyMeetingPagerView {...base} state={{ kind: 'error' }} />)).toContain('could not be loaded')
    const empty = renderToStaticMarkup(<CountyMeetingPagerView {...base} state={{ kind: 'ok', total: 0, items: [] }} />)
    expect(empty).toContain('No meetings on community health on record in Test County')
    expect(empty).not.toContain('county-pager-summary')
  })

  it('reads the cached meetings query and says an unavailable source could not be loaded', () => {
    const render = (data: TopicPlaceMeetings) => {
      const qc = new QueryClient()
      qc.setQueryData(['county-meetings', 100018, 'AL', 'town_1'], data)
      return renderToStaticMarkup(
        <QueryClientProvider client={qc}>
          <CountyMeetingPager topic={100018} stateCode="AL" countyName="Test County" placeIds={['town_1']} subject="community health" />
        </QueryClientProvider>,
      )
    }
    const ok = render({ topic: '100018', state_code: 'AL', available: true, total: 1, items: [meeting('m1')] })
    expect(ok).toContain('Test County: 1 meeting on community health')
    expect(ok).toContain('Council meeting m1')
    expect(render({ topic: '100018', state_code: 'AL', available: false, total: 0, items: [] })).toContain('could not be loaded')
  })

  it('a click again on the place moves to the next meeting and wraps to the first after the last', () => {
    expect(wrapNext(0, 3)).toBe(1)
    expect(wrapNext(2, 3)).toBe(0)
    expect(wrapNext(0, 0)).toBe(0)
  })

  it('names the place at the top and says how to get the next meeting', () => {
    const items = [meeting('m1', { jurisdiction_name: 'Gadsden city' }), meeting('m2')]
    const html = view(items, 0, 2, null, { againVerb: 'click' }).replace(/<!-- -->/g, '')
    expect(html).toContain('<h4 class="county-pager-place">Test County · Gadsden city</h4>')
    expect(html).toContain('Click Test County again for the next meeting (1 of 2)')
    const town = view(items, 1, 2, { against: 3, for: 1 }, { againVerb: 'tap', placeName: 'Gadsden city' }).replace(/<!-- -->/g, '')
    expect(town).toContain('Tap Gadsden city again for the next meeting (2 of 2)')
    // A town's summary gives its own count; the county's sides are not carried onto it.
    expect(town).toContain('Gadsden city: 2 meetings on community health<')
    expect(view([meeting('m1')], 0, 1, null, { againVerb: 'click' })).not.toContain('again for the next meeting')
    expect(view(items)).not.toContain('again for the next meeting')
  })

  it('leads with who spoke where the record names them, and says so where it does not', () => {
    const named = view([meeting('m1', { speaker_label: 'Jane D.', speaker_role: 'Resident' })])
    expect(named).toContain('<span class="qcard-lead-name">Jane D.</span>')
    expect(named).toContain(' · Resident')
    expect(named.indexOf('qcard-lead-name')).toBeLessThan(named.indexOf('<blockquote'))
    expect(named).not.toContain('Speaker not named in the record')
    const unnamed = view([meeting('m1')])
    expect(unnamed).toContain('Speaker not named in the record')
    expect(unnamed).not.toContain('qcard-lead-name')
  })

  it('shows no related state bills on the pager or the map hover cards', () => {
    expect(view([meeting('m1')])).not.toContain('qcard-bills')
    for (const f of ['./StoryCountyMap.tsx', './StoryDotMap.tsx', './CountyMeetingPager.tsx', '../home/StoryStatesMap.tsx', '../home/HomeShapeMap.tsx']) {
      expect(readFileSync(new URL(f, import.meta.url), 'utf8'), f).not.toMatch(/relatedBills=/)
    }
  })
})

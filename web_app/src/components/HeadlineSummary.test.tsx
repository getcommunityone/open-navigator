import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import HeadlineSummary, { SUMMARY_TOOLTIP, pickHeadline, type HeadlineFields } from './HeadlineSummary'
import { StoryCard, TRANSCRIPT_LENS } from './StoryLenses'
import { toCard } from './TopicMeetingList'
import type { TopicMeeting } from '../api/topics'

// #1846: AI headlines on meeting cards. Strings here are test stand-ins.
const hl: HeadlineFields = {
  headline_title: 'Council weighs a zoning change',
  headline_summary: 'The council heard public comment on a zoning change.',
  headline_decisions: [
    { headline: 'Rezoning request', outcome: 'approved' },
    { headline: 'Budget item', outcome: 'tabled' },
    { headline: 'Street closure', outcome: 'denied' },
    { headline: 'Fourth item', outcome: 'continued' },
  ],
  headline_source: 'ai_headline',
}
const render = (hasAnalysis: boolean, h: HeadlineFields) =>
  renderToStaticMarkup(<HeadlineSummary hasAnalysis={hasAnalysis} headline={h} />)

describe('HeadlineSummary', () => {
  it('an analysis summary wins over a headline', () => {
    expect(pickHeadline(true, hl)).toBeNull()
    expect(render(true, hl)).toBe('')
  })

  it('a headline shows with the AI label and tooltip when there is no analysis', () => {
    const h = render(false, hl)
    expect(h).toContain('>Summary<')
    expect(h).not.toContain('AI summary')
    expect(h).toContain(SUMMARY_TOOLTIP)
    expect(h).toContain('The council heard public comment')
    expect(h).toContain('line-clamp-3')
    expect(pickHeadline(false, hl)?.title).toBe('Council weighs a zoning change')
  })

  it('neither analysis nor headline: no headline text', () => {
    expect(render(false, {})).toBe('')
    expect(render(false, { headline_title: null, headline_summary: null })).toBe('')
    expect(pickHeadline(false, { headline_title: 'Only a title' })).toBeNull()
  })

  it('lists up to 3 decisions with neutral outcome chips', () => {
    const h = render(false, hl)
    expect(h).toContain('Rezoning request')
    expect(h).toContain('Street closure')
    expect(h).not.toContain('Fourth item')
    for (const label of ['Approved', 'Tabled', 'Denied']) expect(h).toContain(label)
    // every chip shares one neutral palette: no green/red
    expect(h).not.toMatch(/green|red-|emerald|rose/)
  })

  it('maps an unknown outcome to Unclear', () => {
    const h = render(false, { ...hl, headline_decisions: [{ headline: 'X', outcome: 'weird' }] })
    expect(h).toContain('Unclear')
  })

  it('under a topic filter the evidence quote stays beside the headline', () => {
    const m: TopicMeeting = {
      video_id: 'abc',
      title: 'Recording',
      date: '2026-01-02',
      state_code: 'AL',
      state: 'Alabama',
      city: 'Testville',
      jurisdiction_name: 'Testville',
      video_url: null,
      excerpt: 'we discussed <mark>fluoride</mark> in the water',
      n_keyword_hits: 1,
      ...hl,
    }
    const html = renderToStaticMarkup(
      <StoryCard card={toCard(m)} lens={TRANSCRIPT_LENS} saved={false} onToggleSave={() => {}} onOpen={() => {}} />,
    )
    expect(html).toContain('<mark')
    expect(html).toContain('fluoride')
    expect(html).toContain('>Summary<')
    expect(html).toContain('Council weighs a zoning change')
  })
})

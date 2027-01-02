import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import type { TopicDecision, TopicMeeting } from '../../api/topics'
import { DecisionPanel, SaidQuoteCard } from './TopicRecordCards'

// Test stand-ins, not warehouse figures.
const dec = (id: string): TopicDecision => ({
  decision_id: id,
  source: 'youtube',
  contested: true,
  event_decision_id: id,
  title: `Decision ${id}`,
  excerpt: 'the <mark>firearms</mark> ordinance',
  decision_url: `/decisions/${id}`,
  meeting_url: '/meetings/7',
  video_url: 'https://www.youtube.com/watch?v=abcdefghijk',
  meeting_name: 'City Council',
  meeting_date: '2026-04-08',
  relevance: 'on_topic',
  relevance_basis: 'test',
})

const html = (total: number, n: number) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <DecisionPanel heading="Decisions on gun control" total={total} items={Array.from({ length: n }, (_, i) => dec(String(i)))} testId="t" lead="N decisions." />
    </MemoryRouter>,
  )

describe('DecisionPanel follows the shared display rule (#1289)', () => {
  it('lists a handful of decisions as cards, each linking its decision and meeting', () => {
    const out = html(3, 3)
    expect(out).toContain('data-display="list"')
    expect(out).not.toContain('<details')
    expect(out).toContain('href="/decisions/0"')
    expect(out).toContain('City Council · Apr 8, 2026')
    expect(out).toMatch(/<mark[^>]*>firearms<\/mark>/)
  })
  it('keeps one category under 20 items as a list (the rule, not this panel, decides)', () => {
    expect(html(9, 6)).toContain('data-display="list"')
  })
  it('folds above the list range', () => {
    const out = html(40, 6)
    expect(out).toContain('data-display="units"')
    expect(out).toContain('<details')
    expect(out).toContain('Show the newest 6')
  })
  it('an Open Publica vote opens our meeting page and credits Open Publica (#6071)', () => {
    const vote: TopicDecision = { ...dec('op'), source: 'openpublica', contested: false, event_decision_id: null, decision_url: null, meeting_url: '/meetings/openpublica/m1', video_url: null, source_url: 'https://example.org/m1' }
    const out = renderToStaticMarkup(
      <MemoryRouter>
        <DecisionPanel heading="Decisions" total={40} items={[vote]} testId="t" lead="40 decisions." open />
      </MemoryRouter>,
    )
    expect(out).toMatch(/<a class="topic-story-item-title[^>]*href="\/meetings\/openpublica\/m1"/)
    expect(out).toContain('Vote record: Open Publica')
    expect(out).not.toContain('Decision details')
    expect(out).not.toContain('<details')
  })
  it('draws nothing for 0', () => {
    expect(html(0, 0)).toBe('')
  })
})

describe('SaidQuoteCard role-only speaker (#3064)', () => {
  const meeting = (o: Partial<TopicMeeting>): TopicMeeting => ({
    video_id: 'v1',
    title: 'City Council',
    date: '2026-04-08',
    state_code: 'GA',
    state: 'Georgia',
    city: 'Testville',
    jurisdiction_name: 'Testville',
    video_url: 'https://www.youtube.com/watch?v=abcdefghijk',
    excerpt: 'the <mark>data center</mark> ordinance',
    n_keyword_hits: 1,
    speaker_display_name: null,
    speaker_role: null,
    ...o,
  })
  const render = (m: TopicMeeting) =>
    renderToStaticMarkup(
      <MemoryRouter>
        <ul>
          <SaidQuoteCard m={m} slug="data-centers" />
        </ul>
      </MemoryRouter>,
    )

  it('shows the role alone when the name is absent', () => {
    const out = render(meeting({ speaker_role: 'Resident' }))
    expect(out).toContain('Said by Resident')
    expect(out).not.toContain('Speaker not identified')
  })

  it('shows Speaker not identified when both name and role are absent', () => {
    expect(render(meeting({}))).toContain('Speaker not identified')
  })
})

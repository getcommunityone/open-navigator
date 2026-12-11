import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { SummaryMeetingsView } from './TopicMeetingList'
import type { TopicMeeting } from '../api/topics'

// #3265: test stand-in shaped like a topic_summary_link item, not a warehouse figure.
const item = {
  video_id: 'openpublica:abc123',
  title: 'City Council Regular Meeting',
  date: '2026-12-03',
  state_code: 'AL',
  state: 'Alabama',
  city: null,
  jurisdiction_name: 'Huntsville',
  video_url: null,
  excerpt: 'approved a <mark>stormwater</mark> utility fee',
  excerpt_source: 'openpublica_summary',
  n_keyword_hits: 1,
} as TopicMeeting

describe('#3265 summary meetings', () => {
  it('labels the section as Open Publica summaries kept out of the count', () => {
    const html = renderToStaticMarkup(
      <SummaryMeetingsView topicName="Stormwater" total={1} items={[item]} onOpen={() => {}} />,
    )
    expect(html).toContain('Also in Open Publica&#x27;s meeting summaries')
    expect(html).toContain('1 meeting')
    expect(html).toContain('The quote is from')
    expect(html).toContain('aren&#x27;t in the count above')
    expect(html).toContain('<mark')
  })

  it('shows nothing when there are no summary meetings', () => {
    expect(renderToStaticMarkup(<SummaryMeetingsView topicName="Stormwater" total={0} items={[]} onOpen={() => {}} />)).toBe('')
  })
})

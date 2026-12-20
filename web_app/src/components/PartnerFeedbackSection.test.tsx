import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import PartnerFeedbackSection, {
  feedbackStatusLabel,
  type PartnerFeedbackItem,
} from './PartnerFeedbackSection'

const SAMPLE_ITEMS: PartnerFeedbackItem[] = [
  {
    partner_feedback_id: 1,
    partner_kind: 'researcher',
    about_path: '/stories/data-centers',
    body: 'Missing year note on chart.',
    status: 'received',
    github_issue_number: null,
    created_at: '2026-12-20T00:00:00Z',
  },
  {
    partner_feedback_id: 2,
    partner_kind: 'official',
    about_path: '/jurisdiction/0177256',
    body: 'Roster lists a former member.',
    status: 'logged',
    github_issue_number: 4810,
    created_at: '2026-12-19T00:00:00Z',
  },
  {
    partner_feedback_id: 3,
    partner_kind: 'legislature',
    about_path: '/bill/al-hb-1',
    body: 'Status date updated.',
    status: 'fixed',
    github_issue_number: 4811,
    created_at: '2026-12-18T00:00:00Z',
  },
]

describe('PartnerFeedbackSection (#4770)', () => {
  it('shows NEUTRAL_LINE, privacy notice, and feedback form', () => {
    const html = renderToStaticMarkup(<PartnerFeedbackSection />)
    expect(html).toContain('Partner feedback')
    expect(html).toContain(NEUTRAL_LINE)
    expect(html).toContain('Your name and email')
    expect(html).toContain('never included in any public GitHub issue')
    expect(html).toContain('Send feedback')
  })

  it('shows status labels and GitHub issue links for logged and fixed items', () => {
    expect(feedbackStatusLabel(SAMPLE_ITEMS[0])).toBe('Received')
    expect(feedbackStatusLabel(SAMPLE_ITEMS[1])).toBe('Logged as #4810')
    expect(feedbackStatusLabel(SAMPLE_ITEMS[2])).toBe('Fixed')
    expect(
      feedbackStatusLabel({ status: 'rejected', github_issue_number: null }),
    ).toBe('Closed without logging')

    const html = renderToStaticMarkup(<PartnerFeedbackSection initialItems={SAMPLE_ITEMS} />)
    expect(html).toContain('Received')
    expect(html).toContain('Logged as #4810')
    expect(html).toContain('Fixed (#4811)')
    expect(html).toContain('https://github.com/getcommunityone/open-navigator/issues/4810')
  })
})

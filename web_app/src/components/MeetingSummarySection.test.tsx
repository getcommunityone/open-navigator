import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { howCalculatedLines } from './stance/HowCalculated'
import MeetingSummarySection, {
  HEADLINE_HOW_LINES,
  summaryDate,
  summaryHowLines,
  type MeetingSummaryData,
} from './MeetingSummarySection'
import type { HeadlineChoice } from './HeadlineSummary'

const HEADLINE: HeadlineChoice = {
  title: 'Council weighs the parks levy',
  summary: 'Members discussed a parks levy and a road contract.',
  decisions: [{ headline: 'Road contract', outcome: 'approved' }],
}

const OURS: MeetingSummaryData = {
  text: 'The commission heard two rezoning requests and recommended one.',
  source: 'event_meeting',
  model: 'gemini-2.5-flash-lite',
  made_at: '2026-05-27T22:01:18',
}
const OPEN_PUBLICA: MeetingSummaryData = {
  text: '## Summary\nThe board **adopted** the budget.\n- Item one',
  source: 'openpublica',
  model: null,
  made_at: null,
}
const CLAUDE: MeetingSummaryData = {
  text: 'The council approved the data center rezoning 4 to 1.',
  source: 'claude_pass2',
  model: 'claude-haiku-4-5',
  made_at: '2026-12-11T08:00:00',
}

describe('MeetingSummarySection (#3090)', () => {
  it('shows our AI summary with an ⓘ naming the model and the date', () => {
    const html = renderToStaticMarkup(<MeetingSummarySection summary={OURS} />)
    expect(html).toContain('Summary')
    expect(html).toContain(OURS.text)
    expect(html).toContain('data-summary-source="event_meeting"')
    expect(html).toContain('aria-label="How this was calculated"')
    expect(html).not.toContain('No summary yet')
    const lines = summaryHowLines(OURS)
    expect(lines).toEqual([
      'AI summary of the meeting recording by gemini-2.5-flash-lite.',
      'Made May 27, 2026.',
      'A computer wrote it, so it may contain errors. The recording above is the record.',
    ])
    // The ⓘ draws them as plain bullets, one sentence each.
    expect(howCalculatedLines({ method: lines.join(' '), basis: null })).toEqual([
      'AI summary of the meeting recording by gemini-2.5-flash-lite.',
      'Made May 27, 2026.',
      'A computer wrote it, so it may contain errors.',
      'The recording above is the record.',
    ])
  })

  it("shows Open Publica's summary as markdown and says it is theirs, with no model or date made up", () => {
    const html = renderToStaticMarkup(<MeetingSummarySection summary={OPEN_PUBLICA} />)
    expect(html).toContain('data-summary-source="openpublica"')
    expect(html).toContain('<strong>adopted</strong>')
    expect(html).toContain('Item one')
    expect(html).not.toContain('## Summary')
    const lines = summaryHowLines(OPEN_PUBLICA)
    expect(lines[0]).toBe("Open Publica's AI summary of the same recording, from openpublica.com.")
    expect(lines.join(' ')).not.toMatch(/Made |by /)
  })

  it("names Claude's checked reading when the meeting was read", () => {
    const html = renderToStaticMarkup(<MeetingSummarySection summary={CLAUDE} />)
    expect(html).toContain('data-summary-source="claude_pass2"')
    expect(html).toContain(CLAUDE.text)
    expect(summaryHowLines(CLAUDE)[0]).toContain('by claude-haiku-4-5')
    expect(summaryHowLines(CLAUDE)[1]).toBe('Made December 11, 2026.')
  })

  it('says "No summary yet" with no ⓘ when there is none', () => {
    for (const s of [null, undefined, { ...OURS, text: '   ' }]) {
      const html = renderToStaticMarkup(<MeetingSummarySection summary={s} />)
      expect(html).toContain('No summary yet.')
      expect(html).not.toContain('How this was calculated')
    }
  })

  it('shows only the summary when the meeting also has an AI headline (#3114 review)', () => {
    const html = renderToStaticMarkup(<MeetingSummarySection summary={OURS} headline={HEADLINE} />)
    expect(html).toContain(OURS.text)
    expect(html).not.toContain(HEADLINE.title)
    expect(html).not.toContain(HEADLINE.summary)
    expect(html).not.toContain('ai_headline')
    expect(html.split('How this was calculated').length - 1).toBe(1)
  })

  it('fills the place with the AI headline, labelled in its ⓘ, when there is no summary', () => {
    for (const s of [null, { ...OURS, text: ' ' }]) {
      const html = renderToStaticMarkup(<MeetingSummarySection summary={s} headline={HEADLINE} />)
      expect(html).toContain('data-summary-source="ai_headline"')
      expect(html).toContain(HEADLINE.title)
      expect(html).toContain(HEADLINE.summary)
      expect(html).toContain('Road contract')
      expect(html).not.toContain('No summary yet')
      expect(html.split('How this was calculated').length - 1).toBe(1)
    }
    expect(HEADLINE_HOW_LINES[0]).toContain('part of the meeting transcript')
  })

  it('leaves out a date it cannot read', () => {
    expect(summaryDate(null)).toBeNull()
    expect(summaryDate('not a date')).toBeNull()
    expect(summaryHowLines({ ...OURS, made_at: null, model: null })).toEqual([
      'AI summary of the meeting recording.',
      'A computer wrote it, so it may contain errors. The recording above is the record.',
    ])
  })
})

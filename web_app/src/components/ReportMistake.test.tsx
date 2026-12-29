// #4284: "Report a mistake" on summaries, transcripts, decisions, chat answers and every page.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import ReportMistake, { QUOTE_CHOICES, REPORT_CHOICES, ReportForm, sendReport, type MistakeAbout } from './ReportMistake'
import { reportedAnswer } from './meeting-chat/MeetingChatRuntime'
import { reportedPage, type ReportKind } from '../api/reports'

const { post, track } = vi.hoisted(() => ({ post: vi.fn(), track: vi.fn() }))
vi.mock('../lib/api', () => ({ default: { post }, apiBaseUrl: '/api' }))
vi.mock('../lib/analytics', () => ({ track }))

const SUMMARY: MistakeAbout = { recordType: 'meeting_summary', recordId: '4411', stateCode: 'al', place: 'Testville' }
const PAGE = { pathname: '/meetings/4411', search: '?state=AL&q=my+name' }
const answer = (url = '/meetings/7') =>
  reportedAnswer(
    'How many videos?',
    {
      answer: 'Two.', found: true, mode: 'model', usage: { model: 'test-model' }, prompt_version: '2026-12-17.1',
      citations: [{ title: 'Council', place: 'Testville', date: '2026-01-02', url }],
    },
    { state: 'AL', city: 'Testville' },
  )
const CHAT: MistakeAbout = { recordType: 'chat_answer', chat: answer().chat, stateCode: 'AL', place: 'Testville' }
const form = (about: MistakeAbout, startKind: ReportKind | null = null) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <ReportForm about={about} startKind={startKind} onClose={() => undefined} onSaved={() => undefined} />
    </MemoryRouter>,
  )

beforeEach(() => {
  post.mockReset().mockResolvedValue({ data: { stored: true } })
  track.mockReset()
})

describe('ReportMistake (#4284)', () => {
  it('starts as one button that names the record for a screen reader', () => {
    const h = renderToStaticMarkup(<ReportMistake about={SUMMARY} />)
    expect(h).toContain('aria-expanded="false"')
    expect(h).toMatch(/Report a mistake<span class="sr-only"> in this summary/)
    expect(h).not.toContain('<form')
    expect(renderToStaticMarkup(<ReportMistake about={{ recordType: 'page' }} />)).not.toContain('sr-only')
  })

  it('needs a kind, and words only for "something else"', () => {
    expect(form(SUMMARY).match(/<input[^>]*type="radio"[^>]*>/g)!.every((i) => i.includes('required'))).toBe(true)
    expect(form(SUMMARY)).not.toMatch(/<textarea[^>]*required/)
    expect(form(SUMMARY, 'other')).toMatch(/<textarea[^>]*required/)
  })

  it('points someone whose details are shown to corrections', () => {
    expect(form(SUMMARY, 'privacy')).toContain('href="/corrections"')
    expect(form(SUMMARY, 'wrong_fact')).not.toContain('href="/corrections"')
  })

  it('says what is kept, and that a chat report keeps the question and the answer', () => {
    expect(form(CHAT)).toContain('We keep your question and this answer')
    expect(form(SUMMARY)).not.toContain('We keep your question')
    expect(form(SUMMARY)).toContain('We don’t keep who you are')
  })

  it('sends the record, the kind, the page with only its scope, and the note', async () => {
    expect(await sendReport(SUMMARY, 'wrong_fact', ' The vote was 4 to 3. ', PAGE)).toBe(true)
    expect(post).toHaveBeenCalledWith('/reports', {
      record_type: 'meeting_summary', record_id: '4411', kind: 'wrong_fact', page_path: '/meetings/4411?state=AL',
      state_code: 'AL', place: 'Testville', note: 'The vote was 4 to 3.', chat: null,
    })
    expect(track).toHaveBeenCalledWith('report_mistake', { record_type: 'meeting_summary', content_type: 'wrong_fact' })
  })

  it('is not saved, and counts nothing, when the server fails or keeps nothing', async () => {
    post.mockRejectedValueOnce(new Error('503'))
    expect(await sendReport(SUMMARY, 'missing', '', PAGE)).toBe(false)
    post.mockResolvedValueOnce({ data: { stored: false } })
    expect(await sendReport(SUMMARY, 'missing', '', PAGE)).toBe(false)
    expect(track).not.toHaveBeenCalled()
  })

  it('sends a chat answer with what stands behind it, and no link that is not a link', async () => {
    await sendReport({ ...CHAT, chat: answer('javascript:alert(1)').chat }, 'not_in_sources', '', { pathname: '/chat', search: '' })
    expect(post.mock.calls[0]![1]).toMatchObject({
      record_type: 'chat_answer', record_id: null,
      chat: { question: 'How many videos?', answer: 'Two.', model: 'test-model', prompt_version: '2026-12-17.1', sources: [{ title: 'Council', url: '' }] },
    })
    expect(answer().chat.sources![0]!.url).toBe('/meetings/7')
  })

  it('offers "private" and "something else" on every kind of record, with no choice twice', () => {
    for (const choices of Object.values(REPORT_CHOICES)) {
      const kinds = choices.map(([k]) => k)
      expect(kinds).toEqual(expect.arrayContaining(['privacy', 'other']))
      expect(new Set(kinds).size).toBe(kinds.length)
    }
  })

  it('asks about a quote where it stands beside one, can say it is on the wrong side, and is kept as a transcript report (#5567)', async () => {
    const quote: MistakeAbout = { recordType: 'transcript', recordId: 'side-1', quote: true }
    const form = renderToStaticMarkup(<ReportForm about={quote} onClose={() => {}} onSaved={() => {}} />)
    expect(form).toContain('What is wrong with this quote?')
    expect(form).toContain('The speaker wasn’t on this side')
    // No speaker is shown beside a quote, so there is no "wrong speaker" to report.
    expect(form).not.toContain('The wrong speaker is shown')
    const kinds = QUOTE_CHOICES.map(([k]) => k)
    expect(new Set(kinds).size).toBe(kinds.length)
    expect(kinds).toEqual(expect.arrayContaining(['privacy', 'other']))
    await sendReport(quote, 'not_in_sources', '', { pathname: '/what-people-say', search: '' })
    const sent = post.mock.calls[0]![1] as Record<string, unknown>
    expect([sent.record_type, sent.record_id, sent.kind]).toEqual(['transcript', 'side-1', 'not_in_sources'])
    expect(sent).not.toHaveProperty('quote')
  })

  it('never takes what a reader typed into the address', () => {
    expect(reportedPage({ pathname: '/search', search: '?q=my+name&address=1+Main+St&city=Testville&token=x' })).toBe('/search?city=Testville')
  })
})

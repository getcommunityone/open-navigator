// @vitest-environment jsdom
// #4284: "Report a mistake" on summaries, transcripts, decisions, chat answers and every page.
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { MemoryRouter } from 'react-router-dom'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import ReportMistake, { REPORT_CHOICES, type MistakeAbout } from './ReportMistake'
import { reportedAnswer } from './meeting-chat/MeetingChatRuntime'
import { reportedPage } from '../api/reports'

const { post, track } = vi.hoisted(() => ({ post: vi.fn(), track: vi.fn() }))
vi.mock('../lib/api', () => ({ default: { post }, apiBaseUrl: '/api' }))
vi.mock('../lib/analytics', () => ({ track }))
;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true

const SUMMARY: MistakeAbout = { recordType: 'meeting_summary', recordId: '4411', stateCode: 'al', place: 'Testville' }
let box: HTMLDivElement
let root: Root

beforeEach(() => {
  post.mockReset().mockResolvedValue({ data: { stored: true } })
  track.mockReset()
  window.history.replaceState(null, '', '/meetings/4411?state=AL&q=my+name')
  box = document.body.appendChild(document.createElement('div'))
  root = createRoot(box)
})
afterEach(() => {
  act(() => root.unmount())
  box.remove()
})

const show = (about: MistakeAbout) => act(() => root.render(<MemoryRouter><ReportMistake about={about} /></MemoryRouter>))
const button = (text: string) => [...box.querySelectorAll('button')].find((b) => b.textContent?.includes(text))!
const open = () => act(() => button('Report a mistake').click())
const pick = (kind: string) => act(() => box.querySelector<HTMLInputElement>(`input[value="${kind}"]`)!.click())
const send = () => act(async () => button('Send report').click())
const write = (text: string) =>
  act(() => {
    const area = box.querySelector('textarea')!
    Object.getOwnPropertyDescriptor(HTMLTextAreaElement.prototype, 'value')!.set!.call(area, text)
    area.dispatchEvent(new Event('input', { bubbles: true }))
  })

describe('ReportMistake (#4284)', () => {
  it('starts as one button that names the record for a screen reader, and puts focus in the form', () => {
    show(SUMMARY)
    expect(box.querySelector('form')).toBeNull()
    expect(button('Report a mistake').textContent).toContain('in this summary')
    open()
    expect(button('Report a mistake').getAttribute('aria-expanded')).toBe('true')
    expect(document.activeElement).toBe(box.querySelector('input[type=radio]'))
  })

  it('sends the record, the kind, the page with only its scope, and the note', async () => {
    show(SUMMARY)
    open()
    pick('wrong_fact')
    write('The vote was 4 to 3.')
    await send()
    expect(post).toHaveBeenCalledWith('/reports', {
      record_type: 'meeting_summary', record_id: '4411', kind: 'wrong_fact', page_path: '/meetings/4411?state=AL',
      state_code: 'AL', place: 'Testville', note: 'The vote was 4 to 3.', chat: null,
    })
    expect(box.textContent).toContain('Your report is saved')
    expect(document.activeElement).toBe(box.querySelector('[role=status]'))
    expect(track).toHaveBeenCalledWith('report_mistake', { record_type: 'meeting_summary', content_type: 'wrong_fact' })
  })

  it('starts again on another record', async () => {
    show(SUMMARY)
    open()
    pick('wrong_fact')
    await send()
    show({ ...SUMMARY, recordId: '4412' })
    expect(button('Report a mistake')).toBeTruthy()
  })

  it('does not send without a kind, or "something else" without words', async () => {
    show(SUMMARY)
    open()
    await send()
    pick('other')
    await send()
    expect(post).not.toHaveBeenCalled()
  })

  it('says so when it was not saved, keeps the words and counts nothing', async () => {
    post.mockRejectedValue(new Error('503'))
    show(SUMMARY)
    open()
    pick('missing')
    write('Keep me')
    await send()
    expect(box.querySelector('[role=alert]')!.textContent).toContain('wasn’t saved')
    expect(box.querySelector('textarea')!.value).toBe('Keep me')
    expect(track).not.toHaveBeenCalled()
  })

  it('closes on Escape and gives focus back to the button', () => {
    show(SUMMARY)
    open()
    act(() => box.querySelector('input')!.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true })))
    expect(box.querySelector('form')).toBeNull()
    expect(document.activeElement).toBe(button('Report a mistake'))
  })

  it('points someone whose details are shown to corrections', () => {
    show(SUMMARY)
    open()
    pick('privacy')
    expect(box.querySelector('a[href="/corrections"]')).not.toBeNull()
  })

  it('says a chat report keeps the question and the answer, and sends them', async () => {
    const answer = reportedAnswer('How many videos?', {
      answer: 'Two.', found: true, mode: 'model', usage: { model: 'test-model' }, prompt_version: '2026-12-17.1',
      citations: [{ title: 'Council', place: 'Testville', date: '2026-01-02', url: 'javascript:alert(1)' }],
    }, { state: 'AL', city: 'Testville' })
    show({ recordType: 'chat_answer', chat: answer.chat, stateCode: answer.stateCode, place: answer.place })
    open()
    expect(box.textContent).toContain('We keep your question and this answer')
    pick('not_in_sources')
    await send()
    expect(post.mock.calls[0]![1]).toMatchObject({
      record_type: 'chat_answer', record_id: null,
      chat: { question: 'How many videos?', answer: 'Two.', model: 'test-model', prompt_version: '2026-12-17.1', sources: [{ title: 'Council', url: '' }] },
    })
  })

  it('offers "private" and "something else" on every kind of record, with no choice twice', () => {
    for (const choices of Object.values(REPORT_CHOICES)) {
      const kinds = choices.map(([k]) => k)
      expect(kinds).toEqual(expect.arrayContaining(['privacy', 'other']))
      expect(new Set(kinds).size).toBe(kinds.length)
    }
  })

  it('never takes what a reader typed into the address', () => {
    expect(reportedPage({ pathname: '/search', search: '?q=my+name&address=1+Main+St&city=Testville&token=x' })).toBe('/search?city=Testville')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import MeetingByVideo, { fetchMeetingByVideo, meetingRedirectPath } from './MeetingByVideo'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))
vi.mock('../components/MeetingPlayer', () => ({ default: () => <div data-testid="player" /> }))
vi.mock('../components/OpenPublicaPanel', () => ({ default: () => null }))

const mockedGet = vi.mocked(api.get)

function render(path: string, seed: (qc: QueryClient) => void) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
  seed(qc)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/meetings/video/:videoId" element={<MeetingByVideo />} />
          <Route path="/meetings/:id" element={<div data-testid="meeting-page" />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('MeetingByVideo redirect (#3090)', () => {
  beforeEach(() => mockedGet.mockReset())

  it('goes to the meeting page and keeps ?t=', () => {
    const lookup = { video_id: 'lyDaKVSvZD8', event_meeting_id: 3765 }
    expect(meetingRedirectPath(lookup, '?t=754')).toBe('/meetings/3765?t=754')
    expect(meetingRedirectPath(lookup, '')).toBe('/meetings/3765')
    expect(meetingRedirectPath(lookup, '?')).toBe('/meetings/3765')
  })

  it('stays on the recording page when there is no meeting page', () => {
    expect(meetingRedirectPath(null, '?t=1')).toBeNull()
    expect(meetingRedirectPath(undefined, '')).toBeNull()
    expect(meetingRedirectPath({ video_id: 'x', event_meeting_id: 0 }, '')).toBeNull()
  })

  it('sends a merged Open Publica copy to its YouTube meeting (#3218)', () => {
    expect(meetingRedirectPath({ video_id: 'g6umyGE8XoI', event_meeting_id: 4014 }, '?t=9')).toBe('/meetings/4014?t=9')
    expect(meetingRedirectPath({ video_id: 'f5v1aF_9h4o', event_meeting_id: null }, '')).toBe('/meetings/video/f5v1aF_9h4o')
    // Never loops back to the page asked for.
    expect(meetingRedirectPath({ video_id: 'f5v1aF_9h4o', event_meeting_id: null }, '', 'f5v1aF_9h4o')).toBeNull()
  })

  it('asks the API for the page and treats a 404 as "none"', async () => {
    mockedGet.mockResolvedValueOnce({ data: { video_id: 'lyDaKVSvZD8', event_meeting_id: 3765 }, status: 200, statusText: 'OK' })
    await expect(fetchMeetingByVideo('lyDaKVSvZD8')).resolves.toEqual({ video_id: 'lyDaKVSvZD8', event_meeting_id: 3765 })
    expect(mockedGet).toHaveBeenCalledWith('/meeting/by-video/lyDaKVSvZD8')
    mockedGet.mockRejectedValueOnce({ response: { status: 404 } })
    await expect(fetchMeetingByVideo('noSuchVideo')).resolves.toBeNull()
    mockedGet.mockRejectedValueOnce({ response: { status: 500 } })
    await expect(fetchMeetingByVideo('boom')).rejects.toBeTruthy()
  })

  it('keeps the recording page, with its video, when the lookup found none', () => {
    const html = render('/meetings/video/abcdefghijk', (qc) => {
      qc.setQueryData(['meeting-by-video', 'abcdefghijk'], null)
      qc.setQueryData(['openpublica-by-video', 'abcdefghijk'], null)
    })
    expect(html).toContain('data-testid="player"')
    expect(html).toContain('No summary yet')
    expect(html).not.toContain('meeting-page')
  })

  it('shows the light AI summary, labelled, for a recording with no meeting page (#2602)', () => {
    const html = render('/meetings/video/abcdefghijk', (qc) => {
      qc.setQueryData(['meeting-by-video', 'abcdefghijk'], {
        video_id: 'abcdefghijk',
        event_meeting_id: null,
        headline_title: 'Council weighs the rezoning',
        headline_summary: 'The council heard the rezoning request and set a vote for next month.',
        headline_decisions: [{ headline: 'Set the vote date', outcome: 'approved' }],
        headline_source: 'ai_headline',
      })
      qc.setQueryData(['openpublica-by-video', 'abcdefghijk'], null)
    })
    expect(html).toContain('data-testid="player"')
    expect(html).toContain('data-testid="light-summary"')
    expect(html).toContain('AI summary')
    expect(html).toContain('set a vote for next month')
    expect(html).toContain('Council weighs the rezoning')
    expect(html).not.toContain('No summary yet')
    expect(html).not.toContain('meeting-page')
  })

  it('draws no recording page while it is redirecting', () => {
    const html = render('/meetings/video/lyDaKVSvZD8?t=12', (qc) => {
      qc.setQueryData(['meeting-by-video', 'lyDaKVSvZD8'], { video_id: 'lyDaKVSvZD8', event_meeting_id: 3765 })
    })
    expect(html).not.toContain('data-testid="player"')
    expect(html).not.toContain('No summary yet')
  })
})

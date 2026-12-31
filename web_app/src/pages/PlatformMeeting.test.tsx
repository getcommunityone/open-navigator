// A meeting read from a meeting platform plays on our page (#5915). Names here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import PlatformMeeting from './PlatformMeeting'

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))

const meeting = {
  title: 'Special City Council Meeting', jurisdiction: 'Testville', jurisdiction_id: 'testville_01', state_code: 'AL', date: '2026-12-02',
  source: 'platform', platform: 'vimeo', platform_meeting_id: 'p1', video_url: 'https://vimeo.com/123', source_url: 'https://vimeo.com/123',
  agenda_url: 'https://example.gov/agenda.pdf', minutes_url: null, analyzed: false,
}

function render(data: unknown, search = '') {
  const qc = new QueryClient()
  qc.setQueryData(['platform-meeting', 'p1'], data)
  return renderToStaticMarkup(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={[`/meetings/platform/p1${search}`]}>
        <Routes>
          <Route path="/meetings/platform/:platformMeetingId" element={<PlatformMeeting />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('PlatformMeeting', () => {
  it('plays the recording at the second asked for, with its records', () => {
    const html = render(meeting, '?t=90')
    expect(html).toContain('src="https://player.vimeo.com/video/123?dnt=1#t=90s"')
    expect(html).toContain('Special City Council Meeting')
    expect(html).toContain('https://example.gov/agenda.pdf')
    expect(html).not.toContain('Read the minutes')
    expect(html).toContain('data-testid="not-read"')
  })
  it('has no player for a recording elsewhere, only its link', () => {
    const html = render({ ...meeting, video_url: 'https://example.granicus.com/player/clip/1' })
    expect(html).not.toContain('<iframe')
    expect(html).toContain('Watch the recording')
  })
  it('says when there is no such meeting', () => {
    expect(render(null)).toContain('Meeting not found.')
  })
})

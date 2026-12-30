// The Open Publica meeting page shows its agenda and minutes (#5714). Names here are test fixtures, not records.
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { describe, expect, it, vi } from 'vitest'
import OpenPublicaMeeting from './OpenPublicaMeeting'

vi.mock('../contexts/AuthContext', () => ({ useAuth: () => ({ isAuthenticated: false, isLoading: false, login: () => {} }) }))
vi.mock('../components/MeetingPlayer', () => ({ default: () => null }))
vi.mock('../components/actions/RecordActions', () => ({ default: () => null }))

describe('OpenPublicaMeeting', () => {
  it('shows the agenda and minutes at the top, filed under the meeting’s own key', () => {
    const qc = new QueryClient()
    qc.setQueryData(['meeting-by-video', 'openpublica:abc123'], null)
    qc.setQueryData(['openpublica-meeting', 'abc123'], {
      meeting_id: 'abc123', title: 'Testville City Council', meeting_date: '2026-12-07', body_name: 'City Council',
      jurisdiction_id: 'testville_01', jurisdiction_name: 'Testville', state_code: 'AL', topics: [], summary: null,
      video_id: null, video_url: null, source_url: null, openpublica_url: 'https://example.org/abc123',
      our_event_meeting_id: null, transcript_available: false, attribution: 'Test attribution.',
    })
    qc.setQueryData(['official-documents', 'openpublica:abc123'], {
      video_id: 'openpublica:abc123',
      same_day: [],
      documents: [{ document_type: 'agenda', document_url: 'https://example.gov/a', document_title: null, meeting_date: '2026-12-07', match_basis: 'same_board', source_label: null, opens_here: true }],
    })
    const html = renderToStaticMarkup(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/meetings/openpublica/abc123']}>
          <Routes>
            <Route path="/meetings/openpublica/:meetingId" element={<OpenPublicaMeeting />} />
          </Routes>
        </MemoryRouter>
      </QueryClientProvider>,
    )
    expect(html).toContain('Read the agenda')
    const at = (part: string) => html.indexOf(part)
    expect(at('data-testid="official-documents"')).toBeGreaterThan(at('data-testid="record-top"'))
    expect(at('data-testid="official-documents"')).toBeLessThan(at('>Summary<'))
  })
})

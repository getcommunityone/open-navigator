import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { expect, it, vi } from 'vitest'
import MeetingByVideo from './MeetingByVideo'
import MeetingRecording from './MeetingRecording'

vi.mock('../components/MeetingPlayer', () => ({ default: () => <div data-testid="player" /> }))
vi.mock('../components/OpenPublicaPanel', () => ({ default: () => null }))

const ARCHIVE = 'https://archive.org/download/openpublica-x-y-1/1.mp4'

function render(path: string, seed: [unknown[], unknown][]) {
  const client = new QueryClient()
  for (const [key, value] of seed) client.setQueryData(key, value)
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/meetings/video/:videoId" element={<MeetingByVideo />} />
          <Route path="/meetings/recording" element={<MeetingRecording />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  )
}

it('says "No summary yet" only when no analyzed or Open Publica meeting exists for the video', () => {
  const html = render('/meetings/video/MCFrozzS4e0', [
    [['openpublica-by-video', 'MCFrozzS4e0'], null],
    [['meeting-by-video', 'MCFrozzS4e0'], { event_meeting_id: null, openpublica_meeting_id: null }],
  ])
  expect(html).toContain('No summary yet')
})

it('does not show "No summary yet" while the analyzed meeting is being opened', () => {
  const html = render('/meetings/video/MCFrozzS4e0?t=5', [
    [['openpublica-by-video', 'MCFrozzS4e0'], null],
    [['meeting-by-video', 'MCFrozzS4e0'], { event_meeting_id: 79880, openpublica_meeting_id: null }],
  ])
  expect(html).not.toContain('No summary yet')
})

it('keeps an unresolved Open Publica recording as a labelled outside link', () => {
  const html = render(`/meetings/recording?u=${encodeURIComponent(ARCHIVE)}`, [
    [['meeting-by-recording-url', ARCHIVE], { event_meeting_id: null, openpublica_meeting_id: null }],
  ])
  expect(html).toContain('Open the recording on archive.org')
  expect(html).toContain(`href="${ARCHIVE}"`)
})

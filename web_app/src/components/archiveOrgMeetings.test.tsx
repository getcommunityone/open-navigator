// #5700: the player, the source link and the town's list for a recording on archive.org.
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import RecordingPlayer from './RecordingPlayer'
import { MeetingVideoProvider } from './MeetingVideoContext'
import RecordSource from './record/RecordSource'
import { ArchiveOrgRow } from './place/ArchiveOrgMeetingsList'
import type { ArchiveOrgMeeting } from '../api/internetArchiveMeetings'

vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('react-player/youtube', () => ({ default: ({ url }: { url: string }) => <i data-player="youtube">{url}</i> }))
vi.mock('react-player/file', () => ({ default: ({ url }: { url: string }) => <i data-player="file">{url}</i> }))

function html(node: ReactNode, file?: string | null) {
  const client = new QueryClient()
  if (file !== undefined) client.setQueryData(['archive-org-file', 'item1'], file)
  return renderToStaticMarkup(
    <QueryClientProvider client={client}>
      <MemoryRouter>{node}</MemoryRouter>
    </QueryClientProvider>,
  )
}

describe('a meeting on archive.org (#5700)', () => {
  it('plays its file from the cited moment', () => {
    expect(html(<RecordingPlayer videoId="ia:item1" start={33} />, 'https://archive.org/download/item1/a.mp4')).toContain(
      '<i data-player="file">https://archive.org/download/item1/a.mp4#t=33</i>',
    )
  })

  it('falls back to archive.org’s own player when it has no file we can play', () => {
    expect(html(<RecordingPlayer videoId="ia:item1" start={33} />, null)).toContain('src="https://archive.org/embed/item1?start=33"')
  })

  it('leaves a YouTube recording on YouTube’s player', () => {
    expect(html(<RecordingPlayer videoId="abcdefghijk" />)).toContain('data-player="youtube"')
  })

  it('names archive.org as the source', () => {
    const out = html(
      <MeetingVideoProvider videoId="ia:item1" startAt={33}>
        <RecordSource of="City Council" />
      </MeetingVideoProvider>,
    )
    expect(out).toContain('The recording on archive.org, at 0:33')
    expect(out).toContain('href="https://archive.org/details/item1?start=33"')
    expect(out).not.toContain('YouTube')
  })

  it('opens our own page from the town’s list, with the source as a link of its own', () => {
    const meeting = {
      identifier: 'item1', title: 'City Council', meeting_date: '2026-12-08', creator: 'Example TV',
      source_url: 'https://archive.org/details/item1',
    } as ArchiveOrgMeeting
    const out = html(<ArchiveOrgRow meeting={meeting} />)
    expect(out).toContain('href="/meetings/video/ia%3Aitem1"')
    expect(out).toContain('Source: archive.org')
  })
})

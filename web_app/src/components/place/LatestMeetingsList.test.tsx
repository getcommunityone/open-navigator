// A town's latest meetings (#5915). Names here are test fixtures, not records.
import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { expect, it } from 'vitest'
import type { MeetingCard } from '../../api/meetings'
import LatestMeetingsList from './LatestMeetingsList'

const base = { title: 'City Council', jurisdiction: 'Testville', date: '2026-12-02', source: 'platform', analyzed: false, decision_count: 0, question_count: 0, video_id: null }
const vimeo = { ...base, platform: 'vimeo', platform_meeting_id: 'v1', source_url: 'https://vimeo.com/123', video_url: 'https://vimeo.com/123' } as unknown as MeetingCard
const legistar = { ...base, platform: 'legistar', platform_meeting_id: 'l1', source_url: 'https://testville.legistar.com/MeetingDetail.aspx?ID=1' } as unknown as MeetingCard

it.each([[[vimeo, legistar]], [[legistar, vimeo]]])('keeps the government records link beside our page for the recording', (meetings) => {
  const html = renderToStaticMarkup(
    <MemoryRouter><LatestMeetingsList meetings={meetings} place={{ jurisdiction_id: 't_1', name: 'Testville' }} /></MemoryRouter>,
  )
  expect(html).toContain('href="/meetings/platform/v1"')
  expect(html).toContain('href="https://testville.legistar.com/MeetingDetail.aspx?ID=1"')
})

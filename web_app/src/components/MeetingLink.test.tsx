import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import MeetingLink from './MeetingLink'
import { HearIt } from './JevQuestionReading'

// #3075: meeting links on the data center page and Jev readings open our meeting page, not YouTube.
const r = (el: React.ReactElement) => renderToStaticMarkup(<MemoryRouter>{el}</MemoryRouter>)

describe('MeetingLink', () => {
  it('turns a YouTube URL into /meetings/video/:id, keeping the start time, with no new tab', () => {
    const h = r(<MeetingLink url="https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=95s">Watch</MeetingLink>)
    expect(h).toContain('href="/meetings/video/dQw4w9WgXcQ?t=95"')
    expect(h).not.toContain('_blank')
  })
  it('keeps a non-meeting URL off-site', () => {
    expect(r(<MeetingLink url="https://example.test/page">x</MeetingLink>)).toContain('target="_blank"')
  })
})

describe('HearIt', () => {
  it('opens our video page at the quoted second', () => {
    const h = r(<HearIt item={{ video_id: 'dQw4w9WgXcQ', jump_url: 'https://www.youtube.com/watch?v=dQw4w9WgXcQ&t=42s' }} />)
    expect(h).toContain('href="/meetings/video/dQw4w9WgXcQ?t=42"')
    expect(h).not.toContain('_blank')
  })
  it('falls back to the video id, and sends an Open Publica meeting to its page', () => {
    expect(r(<HearIt item={{ video_id: 'dQw4w9WgXcQ', jump_url: null }} />)).toContain('href="/meetings/video/dQw4w9WgXcQ"')
    expect(r(<HearIt item={{ video_id: 'openpublica:abc', jump_url: null }} />)).toContain('href="/meetings/openpublica/abc"')
  })
})

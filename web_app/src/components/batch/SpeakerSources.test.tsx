import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { SpeakerSource } from '../../api/batchJobs'
import SpeakerSources from './SpeakerSources'

const SOURCES: SpeakerSource[] = [
  {
    key: 'gemini',
    label: 'Gemini audio pass',
    done: 2892,
    total: 305000,
    added_24h: 150,
    last_at: '2026-12-30T09:00:00Z',
    schedule: 'nightly',
  },
  {
    key: 'vidnavigator',
    label: 'VidNavigator, who spoke',
    done: 1026,
    total: 1046,
    added_24h: 0,
    last_at: '2026-12-17T18:00:00Z',
    schedule: 'one_run',
  },
]

describe('SpeakerSources (#5706)', () => {
  it('gives each source its own line: how many, out of how many, and when it runs', () => {
    const html = renderToStaticMarkup(<SpeakerSources sources={SOURCES} nowMs={Date.parse('2026-12-30T19:00:00Z')} />)
    const [gemini, vidnavigator] = html.split('<li').slice(1)
    expect(gemini).toContain('Gemini audio pass')
    expect(gemini).toContain('2,892 of 305,000')
    expect(gemini).toContain('+150 in 24h')
    expect(gemini).toContain('Every night, last added 10h ago')
    expect(vidnavigator).toContain('1,026 of 1,046')
    expect(vidnavigator).toContain('One run, December 17, 2026. Not scheduled')
    expect(vidnavigator).not.toContain('in 24h')
  })

  it('shows nothing when no source is known', () => {
    expect(renderToStaticMarkup(<SpeakerSources sources={[]} />)).toBe('')
  })
})

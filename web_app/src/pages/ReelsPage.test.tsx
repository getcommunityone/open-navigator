// @vitest-environment node
// Every record here is a test stand-in.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter } from 'react-router-dom'
import { describe, expect, it } from 'vitest'
import ReelStage from '../components/reels/ReelStage'
import { routeMeta } from '../utils/routeMeta'
import type { Reel } from '../utils/reels'

const reel: Reel = {
  id: 'abcdefghijk@10', topicSlug: 's', topicName: 'Data centers', videoId: 'abcdefghijk', meetingId: 5, start: 10, end: 50,
  meetingUrl: '/meetings/5?t=10', title: 'Council', headline: null, place: 'Testville, AL', date: null, excerpt: 'a <mark>data center</mark>',
}
const draw = (playing: boolean) =>
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MemoryRouter>
        <ReelStage reel={reel} playing={playing} following={false} onPlay={() => {}} onAction={() => {}} />
      </MemoryRouter>
    </QueryClientProvider>,
  )

describe('/reels', () => {
  it('is a route with its own title', () => {
    expect(readFileSync(new URL('../App.tsx', import.meta.url), 'utf8')).toContain('path="/reels"')
    expect(routeMeta('/reels').page).toBe('Reels')
  })
  it('loads no player until Play, then plays the clip’s start to end', () => {
    expect(draw(false)).not.toContain('<iframe')
    expect(draw(true)).toContain('start=10&amp;end=50')
  })
  it('has buttons for both swipes, and says a follow turns alerts on', () => {
    const html = draw(false)
    expect(html).toContain('aria-label="Skip: not interested"')
    expect(html).toContain('aria-label="Follow Data centers"')
    expect(html).toContain('turns on its alerts')
    expect(html).toContain('href="/meetings/5?t=10"')
  })
})

// A recording opened at a cited moment (#5626): moved and paused before its first frame, a YouTube player stays black.
import { readFileSync } from 'node:fs'
import { renderToStaticMarkup } from 'react-dom/server'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { describe, expect, it, vi } from 'vitest'
import { firstPlayJump, jumpAndPlay } from '../lib/youtubeEmbed'
import MeetingPlayer from './MeetingPlayer'

const drawn = vi.hoisted(() => ({ props: null as null | { playing: boolean; config: { playerVars: { start?: number } } } }))
vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('react-player/youtube', () => ({
  default: (props: NonNullable<typeof drawn.props>) => {
    drawn.props = props
    return <div data-testid="video" />
  },
}))

function show(startAt?: number) {
  renderToStaticMarkup(
    <QueryClientProvider client={new QueryClient()}>
      <MeetingPlayer videoId="abcdefghijk" startAt={startAt} />
    </QueryClientProvider>,
  )
  return drawn.props!
}

describe('a recording opened at a cited moment (#5626)', () => {
  it('is built with the moment, and waits for the reader to press play', () => {
    expect(show(33.4).config.playerVars.start).toBe(33)
    expect(show(33.4).playing).toBe(false)
  })

  it('has no start time on a page with no cited moment', () => {
    expect(show().config.playerVars).not.toHaveProperty('start')
  })

  it('is never moved when it is ready, only when it plays', () => {
    const src = readFileSync(new URL('./MeetingPlayer.tsx', import.meta.url), 'utf8')
    const ready = src.slice(src.indexOf('onReady={'), src.indexOf('onPlay={'))
    expect(ready).toContain('setPlayedSeconds(openAt)')
    expect(ready).not.toMatch(/seekTo|jumpAndPlay/)
    // Every move goes through jumpAndPlay, which doesn't pause.
    expect(src).not.toMatch(/\.seekTo\(/)
  })

  it('moves on the first play only when the player began somewhere else', () => {
    expect(firstPlayJump(33.4, 33)).toBeNull()
    expect(firstPlayJump(33.4, 0)).toBe(33.4)
    expect(firstPlayJump(33.4, undefined)).toBe(33.4)
    expect(firstPlayJump(0, 0)).toBeNull()
    expect(firstPlayJump(null, 0)).toBeNull()
  })

  it('tells react-player not to pause after the move', () => {
    const seekTo = vi.fn()
    jumpAndPlay({ seekTo }, 33.4)
    expect(seekTo).toHaveBeenCalledWith(33.4, 'seconds', true)
    expect(() => jumpAndPlay(null, 1)).not.toThrow()
  })
})

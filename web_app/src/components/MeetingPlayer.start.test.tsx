// @vitest-environment jsdom
import { act } from 'react'
import { createRoot, type Root } from 'react-dom/client'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import MeetingPlayer from './MeetingPlayer'

const seekTo = vi.fn()
let now = 0
let props: { onReady: () => void; onPlay: () => void; playing: boolean; config: { playerVars: { start?: number } } }
vi.mock('../lib/api', () => ({ default: { get: vi.fn(() => new Promise(() => {})) } }))
vi.mock('react-player/youtube', async () => {
  const { forwardRef, useImperativeHandle } = await import('react')
  return {
    default: forwardRef((p: typeof props, ref) => {
      props = p
      useImperativeHandle(ref, () => ({ seekTo, getCurrentTime: () => now }))
      return <div data-testid="video" />
    }),
  }
})

let root: Root
let host: HTMLElement
function show(startAt?: number) {
  act(() => {
    root.render(
      <QueryClientProvider client={new QueryClient({ defaultOptions: { queries: { retry: false } } })}>
        <MeetingPlayer videoId="abcdefghijk" startAt={startAt} />
      </QueryClientProvider>,
    )
  })
}
beforeEach(() => {
  ;(globalThis as { IS_REACT_ACT_ENVIRONMENT?: boolean }).IS_REACT_ACT_ENVIRONMENT = true
  seekTo.mockClear()
  now = 0
  host = document.body.appendChild(document.createElement('div'))
  root = createRoot(host)
})
afterEach(() => {
  act(() => root.unmount())
  host.remove()
})

describe('a recording opened at a cited moment (#5626)', () => {
  it('is built with the moment, and nothing moves it before the reader presses play', () => {
    show(33.4)
    act(() => props.onReady())
    expect(props.config.playerVars.start).toBe(33)
    expect(seekTo).not.toHaveBeenCalled()
    expect(props.playing).toBe(false)
  })

  it('starts there on the first play, and moves only if the player began somewhere else', () => {
    show(33.4)
    act(() => props.onReady())
    now = 33
    act(() => props.onPlay())
    expect(seekTo).not.toHaveBeenCalled()
  })

  it('goes to the moment once when the player began at 0:00, without pausing it', () => {
    show(33.4)
    act(() => props.onReady())
    act(() => props.onPlay())
    act(() => props.onPlay())
    expect(seekTo.mock.calls).toEqual([[33.4, 'seconds', true]])
  })

  it('plays when the reader presses the cited moment', () => {
    show(33.4)
    act(() => (host.querySelector('button') as HTMLButtonElement).click())
    expect(seekTo).toHaveBeenCalledWith(33.4, 'seconds', true)
    expect(props.playing).toBe(true)
  })

  it('has no start time on a page with no cited moment', () => {
    show()
    act(() => props.onReady())
    act(() => props.onPlay())
    expect(props.config.playerVars.start).toBeUndefined()
    expect(seekTo).not.toHaveBeenCalled()
  })
})

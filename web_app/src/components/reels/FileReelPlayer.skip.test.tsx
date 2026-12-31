// @vitest-environment node
// Skipping and keeping on in our own file player (#5900): once the reader has done either, the clip's end second no longer
// stops the recording. There is no DOM here, so React's hooks and the video are small stand-ins.
import type { ReactElement } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import FileReelPlayer, { type FileReelPlayerHandle, type FileReelPlayerProps } from './FileReelPlayer'

const refs = vi.hoisted(() => [] as { current: unknown }[])
vi.mock('react', async (load) => ({
  ...(await load<typeof import('react')>()),
  useState: (first: unknown) => [first, () => {}],
  useRef: (first: unknown) => {
    const ref = { current: first }
    refs.push(ref)
    return ref
  },
  useCallback: <T,>(run: T) => run,
  useEffect: () => {},
  useImperativeHandle: (ref: { current: unknown }, make: () => unknown) => void (ref.current = make()),
}))

type Video = { onTimeUpdate: () => void }
const draw = FileReelPlayer as unknown as { render: (props: FileReelPlayerProps, ref: { current: FileReelPlayerHandle | null }) => ReactElement<Video> }

let handle: { current: FileReelPlayerHandle | null }
let element: ReactElement<Video>
let video: { currentTime: number; paused: boolean; ended: boolean; muted: boolean; play: ReturnType<typeof vi.fn>; pause: ReturnType<typeof vi.fn> }
let states: string[]

beforeEach(() => {
  refs.length = 0
  states = []
  handle = { current: null }
  element = draw.render({ src: 'https://archive.org/download/test-town/meeting.mp4', start: 10, end: 70, title: 'A clip', onStateChange: (s) => void states.push(s) }, handle)
  video = { currentTime: 60, paused: false, ended: false, muted: false, play: vi.fn(async () => {}), pause: vi.fn() }
  // The first ref the player takes is the video's.
  refs[0].current = video
})
/** The video reaching `second` as it plays. */
const reaches = (second: number) => {
  video.currentTime = second
  element.props.onTimeUpdate()
}

describe('the file player', () => {
  it('stops at the clip’s end when left alone', () => {
    reaches(70)
    expect(video.pause).toHaveBeenCalled()
    expect(states).toEqual(['ended'])
  })

  it('plays past the end once the reader has skipped on', () => {
    expect(handle.current!.seek(15)).toBe(true)
    expect(video.currentTime).toBe(75)
    reaches(90)
    expect(video.pause).not.toHaveBeenCalled()
    expect(states).toEqual([])
  })

  it('starts again when the reader skips back from the end', () => {
    reaches(70)
    handle.current!.seek(-15)
    expect(video.currentTime).toBe(55)
    expect(video.play).toHaveBeenCalled()
  })

  it('plays on from the end when asked to keep watching', () => {
    reaches(70)
    handle.current!.keepWatching()
    expect(video.currentTime).toBe(70)
    expect(video.play).toHaveBeenCalled()
    video.pause.mockClear()
    reaches(200)
    expect(video.pause).not.toHaveBeenCalled()
  })

  it('cannot skip with no video', () => {
    refs[0].current = null
    expect(handle.current!.seek(15)).toBe(false)
  })
})

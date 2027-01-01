// @vitest-environment node
// Skipping and keeping on in our own file player (#5900): once the reader has done either, the clip's end second no longer
// stops the recording. There is no DOM here, so React's hooks and the video are small stand-ins.
import type { ReactElement } from 'react'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import type { PlayerClock } from './useClipPlayer'
import FileReelPlayer, { type FileReelPlayerHandle, type FileReelPlayerProps } from './FileReelPlayer'

const refs = vi.hoisted(() => [] as { current: unknown }[])
/** What the player was told to remember, in order. */
const told = vi.hoisted(() => [] as unknown[])
vi.mock('react', async (load) => ({
  ...(await load<typeof import('react')>()),
  useState: (first: unknown) => [first, (next: unknown) => void told.push(next)],
  useRef: (first: unknown) => {
    const ref = { current: first }
    refs.push(ref)
    return ref
  },
  useCallback: <T,>(run: T) => run,
  useEffect: () => {},
  useImperativeHandle: (ref: { current: unknown }, make: () => unknown) => void (ref.current = make()),
}))

type Video = { onTimeUpdate: () => void; onError: () => void }
const draw = FileReelPlayer as unknown as { render: (props: FileReelPlayerProps, ref: { current: FileReelPlayerHandle | null }) => ReactElement<Video> }

let handle: { current: FileReelPlayerHandle | null }
let element: ReactElement<Video>
let video: { currentTime: number; paused: boolean; ended: boolean; muted: boolean; play: ReturnType<typeof vi.fn>; pause: ReturnType<typeof vi.fn> }
let states: string[]

const clock: { current: PlayerClock | null } = { current: null }
function open(src: string, offset = 0) {
  refs.length = 0
  told.length = 0
  states = []
  handle = { current: null }
  element = draw.render({ src, start: 10, end: 70, offset, clockRef: clock, title: 'A clip', onStateChange: (s) => void states.push(s) }, handle)
  video = { currentTime: 60, paused: false, ended: false, muted: false, play: vi.fn(async () => {}), pause: vi.fn() }
  // The first ref the player takes is the video's.
  refs[0].current = video
}
beforeEach(() => open('https://city.example.gov/meeting.mp4'))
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

describe('a clip archive.org cuts for us (#6010)', () => {
  const MP4 = 'https://archive.org/download/test-town/meeting.mp4'
  // The copy is 100 seconds behind the recording: the clip, 10 to 70, is 110 to 170 in it, and 0 to 60 in the cut.
  const cut = `${MP4}?start=110&end=170`
  beforeEach(() => open(MP4, 100))

  it('stops at the cut’s own end and tells the captions the recording’s second', () => {
    reaches(25)
    expect(clock.current?.second).toBe(35)
    expect(states).toEqual([])
    reaches(60)
    expect(states).toEqual(['ended'])
  })

  it('skips inside the cut', () => {
    video.currentTime = 20
    handle.current!.seek(15)
    expect(video.currentTime).toBe(35)
    expect(told).toEqual([])
  })

  it.each([
    ['on past it', 55, 15, 180],
    ['back before it', 5, -15, 100],
  ])('opens the whole recording to skip %s', (_, from, by, at) => {
    video.currentTime = from
    expect(handle.current!.seek(by)).toBe(true)
    expect(told).toEqual([{ url: cut, at, free: true }])
  })

  it('opens the whole recording to keep watching, from the clip’s end', () => {
    handle.current!.keepWatching()
    expect(told).toEqual([{ url: cut, at: 170, free: true }])
  })

  it('tries the whole recording when the cut does not load', () => {
    element.props.onError()
    expect(told).toEqual([{ url: cut, at: 110, free: false }])
    expect(states).toEqual([])
  })
})

// Play and Pause beside Prev and Next on a phone (#5590). The player is YouTube's own: it takes the command and says what it
// is doing, so the button is right when the reader pauses on the player itself, and when the clip ends.
import { useEffect, useRef, useState } from 'react'
import { youtubeClipEmbedUrl } from '../../lib/youtubeEmbed'
import type { Reel } from '../../utils/reels'

const HOST = 'https://www.youtube-nocookie.com'

export const clipPlayerUrl = (reel: Pick<Reel, 'videoId' | 'start' | 'end'>): string => `${youtubeClipEmbedUrl(reel.videoId, reel.start, reel.end)}&enablejsapi=1`

export type PlayerState = 'running' | 'stopped' | 'ended'

/** What one message from the player says it is doing; null for a message about something else. */
export function readPlayerState(message: unknown): PlayerState | null {
  if (typeof message !== 'string') return null
  try {
    const { event, info } = JSON.parse(message) as { event?: string; info?: unknown }
    const state = event === 'onStateChange' ? info : (info as { playerState?: unknown } | null | undefined)?.playerState
    if (typeof state !== 'number') return null
    // YouTube's numbers: 0 ended, 1 playing, 3 loading the next seconds; 2 paused, 5 and -1 not started.
    return state === 0 ? 'ended' : state === 1 || state === 3 ? 'running' : 'stopped'
  } catch {
    return null
  }
}

/** The second one message says the recording is at; null when it doesn't say. */
export function readPlayerSecond(message: unknown): number | null {
  if (typeof message !== 'string') return null
  try {
    const { info } = JSON.parse(message) as { info?: { currentTime?: unknown } | null }
    const at = info?.currentTime
    return typeof at === 'number' && Number.isFinite(at) ? at : null
  } catch {
    return null
  }
}

/** Where the recording is, as the player last said, and when it said so. */
export interface PlayerClock {
  second: number
  heard: number
}

/** `playing`: the player is on the card. `running`: it is playing now, as far as it has told us. */
export function useClipPlayer(playing: boolean, onPlay: () => void) {
  const frame = useRef<HTMLIFrameElement>(null)
  const [state, setState] = useState<PlayerState>('running')
  // A clip that ended is played again from its start, which only a new player does.
  const [take, setTake] = useState(0)
  const clock = useRef<PlayerClock | null>(null)
  const send = (message: object) => frame.current?.contentWindow?.postMessage(JSON.stringify(message), HOST)
  useEffect(() => {
    if (!playing) return
    setState('running')
    clock.current = null
    // The player answers once it is ready, so it is asked until it does.
    let asked = 0
    const ask = window.setInterval(() => {
      send({ event: 'listening', id: 'reel' })
      if (++asked >= 40) window.clearInterval(ask)
    }, 250)
    const hear = (e: MessageEvent) => {
      if (e.origin !== HOST || e.source !== frame.current?.contentWindow) return
      window.clearInterval(ask)
      const second = readPlayerSecond(e.data)
      if (second !== null) clock.current = { second, heard: performance.now() }
      const says = readPlayerState(e.data)
      if (says) setState(says)
    }
    window.addEventListener('message', hear)
    return () => {
      window.clearInterval(ask)
      window.removeEventListener('message', hear)
    }
  }, [playing, take])
  const running = playing && state === 'running'
  const toggle = () => {
    if (!playing) return onPlay()
    if (state === 'ended') setTake((n) => n + 1)
    else send({ event: 'command', func: running ? 'pauseVideo' : 'playVideo', args: [] })
    setState(running ? 'stopped' : 'running')
  }
  /** YouTube's own small captions, which would say the same words twice while ours are up (#5749). */
  const showOwnCaptions = (on: boolean) => send({ event: 'command', func: on ? 'loadModule' : 'unloadModule', args: ['captions'] })
  return { frame, take, running, toggle, clock, showOwnCaptions }
}

// Play and Pause beside Prev and Next on a phone (#5590). The player is YouTube's own: it takes the command and says what it
// is doing, so the button is right when the reader pauses on the player itself, and when the clip ends. One player stays
// while clips play, and each later clip is sent to it: a phone starts a video by itself only in a player the reader has
// already started (owner, 2026-12-31).
import { useEffect, useRef, useState } from 'react'
import { youtubeClipEmbedUrl } from '../../lib/youtubeEmbed'
import type { Reel } from '../../utils/reels'

const HOST = 'https://www.youtube-nocookie.com'

export const clipPlayerUrl = (reel: Pick<Reel, 'videoId' | 'start' | 'end'>): string => `${youtubeClipEmbedUrl(reel.videoId, reel.start, reel.end)}&enablejsapi=1`

/** `refused`: YouTube won't play this video here. */
export type PlayerState = 'running' | 'stopped' | 'ended' | 'refused'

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

/** Whether one message says YouTube won't play the video here: 100 it is gone or private, 101 and 150 its owner doesn't let other sites play it (#6010). */
export function readPlayerRefusal(message: unknown): boolean {
  if (typeof message !== 'string') return false
  try {
    const { event, info } = JSON.parse(message) as { event?: string; info?: unknown }
    return event === 'onError' && [100, 101, 150].includes(Number(info))
  } catch {
    return false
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

/** How far before its start a player may begin: YouTube starts on a frame it can draw from. */
const EARLY_SECONDS = 15

/** `playing`: the player is on the card. `running`: it is playing now, as far as it has told us. */
export function useClipPlayer(playing: boolean, onPlay: () => void, clip: Pick<Reel, 'id' | 'videoId' | 'start' | 'end'>) {
  const { id, videoId, start, end } = clip
  const frame = useRef<HTMLIFrameElement>(null)
  const [state, setState] = useState<PlayerState>('running')
  // Another clip on the same card: what the player said of the last one doesn't hold for it.
  const [saidOf, setSaidOf] = useState(id)
  // A new player is made only when the one there can't be told what to play.
  const [take, setTake] = useState(0)
  if (saidOf !== id) {
    setSaidOf(id)
    setState('running')
    // The player that refused the last clip was put away.
    if (state === 'refused') setTake((n) => n + 1)
  }
  // The address the player was made with. It stays while the player does: a changed address would load it again.
  const [made, setMade] = useState({ take: -1, src: '' })
  if (playing && made.take !== take) setMade({ take, src: clipPlayerUrl(clip) })
  else if (!playing && made.take !== -1) setMade({ take: -1, src: '' })
  const src = made.take === take ? made.src : clipPlayerUrl(clip)
  const clock = useRef<PlayerClock | null>(null)
  /** The player has answered, so it takes commands. */
  const ready = useRef(false)
  /** False from a clip being sent until the player is in it: an end it reports until then is the clip before's. */
  const armed = useRef(true)
  /** The player, and the clip it was last given. */
  const given = useRef<{ take: number; id: string } | null>(null)
  /** The reader moved about in the recording, or asked for more: the clip's end second no longer stops anything. */
  const free = useRef(false)
  /** A player that stopped at that second all the same has been sent on from there, once. */
  const sentOn = useRef(false)
  const bounded = () => {
    free.current = false
    sentOn.current = false
  }
  const send = (message: object) => frame.current?.contentWindow?.postMessage(JSON.stringify(message), HOST)
  const load = (from: number = start, until: number | null = end) => {
    armed.current = false
    clock.current = null
    send({ event: 'command', func: 'loadVideoById', args: [{ videoId, startSeconds: Math.floor(from), ...(until === null ? {} : { endSeconds: Math.ceil(until) }) }] })
  }
  useEffect(() => {
    if (!playing) {
      given.current = null
      return
    }
    const was = given.current
    if (was?.take !== take) {
      // A new player has its clip in its address.
      ready.current = false
      armed.current = true
      clock.current = null
      bounded()
    } else if (was.id !== id) {
      // Still opening, a command would be lost.
      if (!ready.current) return setTake((n) => n + 1)
      bounded()
      load()
    }
    given.current = { take, id }
    setState('running')
    // The player answers once it is ready, so it is asked until it does.
    let asked = 0
    const ask = window.setInterval(() => {
      send({ event: 'listening', id: 'reel' })
      if (++asked >= 40) window.clearInterval(ask)
    }, 250)
    let lately: PlayerState | null = null
    const hear = (e: MessageEvent) => {
      if (e.origin !== HOST || e.source !== frame.current?.contentWindow) return
      ready.current = true
      window.clearInterval(ask)
      if (readPlayerRefusal(e.data)) return setState('refused')
      const second = readPlayerSecond(e.data)
      if (second !== null) clock.current = { second, heard: performance.now() }
      const says = readPlayerState(e.data)
      if (says) lately = says
      const at = clock.current?.second
      if (!armed.current && lately === 'running' && at !== undefined && (free.current || (at >= start - EARLY_SECONDS && at < end))) armed.current = true
      // At its end second the player may call itself paused rather than ended: either way the clip is over.
      const over = says === 'ended' || (says === 'stopped' && !free.current && at !== undefined && at >= end - 0.5)
      if (!over) {
        if (says) setState(says)
        return
      }
      if (!armed.current) return
      if (free.current && !sentOn.current && at !== undefined && Math.abs(at - end) < 2) {
        sentOn.current = true
        load(at, null)
      } else setState('ended')
    }
    window.addEventListener('message', hear)
    return () => {
      window.clearInterval(ask)
      window.removeEventListener('message', hear)
    }
    // `send` and `load` are new on each render and read the clip named here.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [playing, take, id, videoId, start, end])
  const running = playing && state === 'running'
  const toggle = () => {
    if (!playing) return onPlay()
    if (state === 'ended') {
      // Watch again, in the same player.
      bounded()
      if (ready.current) load()
      else setTake((n) => n + 1)
    } else send({ event: 'command', func: running ? 'pauseVideo' : 'playVideo', args: [] })
    setState(running ? 'stopped' : 'running')
  }
  /** Back or on by `by` seconds. False while the player hasn't said where it is. */
  const seek = (by: number) => {
    const at = clock.current
    if (!playing || !at) return false
    const now = at.second + (running ? Math.min((performance.now() - at.heard) / 1000, 1.5) : 0)
    const to = Math.max(0, now + by)
    free.current = true
    send({ event: 'command', func: 'seekTo', args: [to, true] })
    clock.current = { second: to, heard: performance.now() }
    if (state === 'ended') {
      send({ event: 'command', func: 'playVideo', args: [] })
      setState('running')
    }
    return true
  }
  /** On from the clip's last second, with no end. */
  const keepWatching = () => {
    free.current = true
    sentOn.current = true
    load(end, null)
    setState('running')
  }
  /** YouTube's own small captions, which would say the same words twice while ours are up (#5749). */
  const showOwnCaptions = (on: boolean) => send({ event: 'command', func: on ? 'loadModule' : 'unloadModule', args: ['captions'] })
  const ended = playing && state === 'ended'
  const refused = playing && state === 'refused'
  return { frame, src, take, running, ended, refused, toggle, seek, keepWatching, clock, showOwnCaptions }
}

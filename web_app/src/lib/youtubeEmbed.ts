/**
 * YouTube embed URLs for playing a meeting recording in place (#972).
 *
 * The privacy-enhanced host (youtube-nocookie.com) sets no cookies until the viewer plays. The embed is only ever built
 * when the viewer has asked for the video (a click on a meeting dot), so `autoplay=1` starts what they asked for; nothing
 * is fetched from YouTube before that click.
 */

import { archiveIdentifier, archivePageAt, archiveVideoId } from './archiveOrg'

const YT_ID = /^[A-Za-z0-9_-]{11}$/

/** The video id of a YouTube watch / short / embed URL, or null when the URL isn't a YouTube recording. */
export function youtubeVideoId(url: string | null | undefined): string | null {
  if (!url) return null
  let u: URL
  try {
    u = new URL(url)
  } catch {
    return null
  }
  const host = u.hostname.replace(/^www\.|^m\./, '')
  let id: string | null = null
  if (host === 'youtu.be') id = u.pathname.slice(1).split('/')[0] ?? null
  else if (host === 'youtube.com' || host === 'youtube-nocookie.com') {
    id = u.searchParams.get('v') ?? u.pathname.match(/^\/(?:embed|shorts|live)\/([^/?#]+)/)?.[1] ?? null
  }
  return id && YT_ID.test(id) ? id : null
}

/** The embed URL for `videoId`, starting at `start` seconds (whole seconds; none or negative starts at the beginning). */
export function youtubeEmbedUrl(videoId: string, start?: number | null): string {
  const q = new URLSearchParams({ autoplay: '1', rel: '0', playsinline: '1' })
  if (start != null && Number.isFinite(start) && start > 0) q.set('start', String(Math.floor(start)))
  return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(videoId)}?${q.toString()}`
}

/**
 * The map hover card's embed (#1277): plays on its own, muted, at `start` seconds, inline on iOS, with YouTube's own controls.
 * The owner asked for this on desktop hover only; the maps never build it on a phone, from keyboard focus, or under reduced
 * motion / data saving. Privacy-enhanced host, as above.
 */
export function youtubeHoverEmbedUrl(videoId: string, start?: number | null, opts: { sound?: boolean } = {}): string {
  const s = start != null && Number.isFinite(start) && start > 0 ? `&start=${Math.floor(start)}` : ''
  // #2975: enablejsapi lets the card turn the sound on or off without a reload; `sound` starts it with sound.
  return `https://www.youtube-nocookie.com/embed/${encodeURIComponent(videoId)}?autoplay=1&mute=${opts.sound ? 0 : 1}${s}&playsinline=1&controls=1&rel=0&enablejsapi=1`
}

/** "1:02:05" / "4:07" for a start time in seconds, for the modal's "from" line. */
export function clockTime(seconds: number): string {
  const s = Math.max(0, Math.floor(seconds))
  const h = Math.floor(s / 3600)
  const m = Math.floor((s % 3600) / 60)
  const sec = String(s % 60).padStart(2, '0')
  return h ? `${h}:${String(m).padStart(2, '0')}:${sec}` : `${m}:${sec}`
}

/**
 * Where a quote's "watch" link goes (#2725): the YouTube recording at the quote when the meeting has one of its own
 * (`youtubeId`: an Open Publica meeting's recording; its `videoUrl` is the openpublica.com citation page), else the video
 * URL, at the quote when it is a YouTube or archive.org (#5700) URL and the second is known.
 */
export function quoteWatchUrl(videoUrl: string | null | undefined, startSeconds: number | null | undefined, youtubeId?: string | null): string | null {
  if (youtubeId && YT_ID.test(youtubeId)) {
    const t = startSeconds != null && Number.isFinite(startSeconds) && startSeconds > 0 ? `&t=${Math.floor(startSeconds)}s` : ''
    return `https://www.youtube.com/watch?v=${encodeURIComponent(youtubeId)}${t}`
  }
  if (!videoUrl) return null
  const archiveId = archiveIdentifier(archiveVideoId(videoUrl))
  if (archiveId) return archivePageAt(archiveId, startSeconds)
  if (startSeconds == null || !Number.isFinite(startSeconds) || !/youtu\.?be/.test(videoUrl)) return videoUrl
  return `${videoUrl}${videoUrl.includes('?') ? '&' : '?'}t=${Math.floor(startSeconds)}s`
}

/**
 * A clip of the recording: the same privacy-enhanced embed, playing from `start` to `end`. Nothing is copied or re-hosted.
 * `cc_load_policy=1` opens it with YouTube's own captions on, where the recording has them (#5591); its CC button turns them off.
 */
export function youtubeClipEmbedUrl(videoId: string, start: number, end: number): string {
  return `${youtubeEmbedUrl(videoId, start)}&end=${Math.ceil(end)}&cc_load_policy=1`
}

/**
 * Move a react-player to `seconds` without its usual pause straight after (#5626). A YouTube player that is moved and
 * paused before its first frame stays black and won't play. The third argument is react-player's own; its types leave it out.
 */
export function jumpAndPlay(player: object | null, seconds: number): void {
  ;(player as { seekTo(amount: number, type: 'seconds', keepPlaying: boolean): void } | null)?.seekTo(seconds, 'seconds', true)
}

/** Where a recording's first play has to move to: null when no moment is cited, or the player already began within 2 seconds of it. */
export function firstPlayJump(openAt: number | null, now: number | null | undefined): number | null {
  return openAt != null && Math.abs((now ?? 0) - openAt) > 2 ? openAt : null
}

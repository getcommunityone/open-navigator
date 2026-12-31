// Pure URL and clip-window helpers for FileReelPlayer (#5702).

export type FilePlayerState = 'running' | 'stopped' | 'ended'

/** True only for http:// or https:// media URLs; rejects javascript:, data:, and malformed strings. */
export function isSafeMediaUrl(url: string | null | undefined): boolean {
  if (!url) return false
  try {
    const { protocol } = new URL(url)
    return protocol === 'https:' || protocol === 'http:'
  } catch {
    return false
  }
}

/** Normalize a clip's [start, end] seconds to finite non-negative bounds with end >= start. */
export function clipWindow(rawStart: number, rawEnd: number): { start: number; end: number; hasEnd: boolean } {
  const start = Number.isFinite(rawStart) && rawStart > 0 ? Math.floor(rawStart) : 0
  const end = Number.isFinite(rawEnd) && rawEnd > start ? Math.ceil(rawEnd) : start
  return { start, end, hasEnd: end > start }
}

/**
 * Media Fragments URI (`#t=start,end`) for an HTTP(S) recording so browsers issue Range requests right at the clip's
 * start second. Returns null when the URL isn't safe to play.
 */
export function fileClipMediaUrl(src: string, rawStart: number, rawEnd: number): string | null {
  if (!isSafeMediaUrl(src)) return null
  const u = new URL(src)
  const { start, end, hasEnd } = clipWindow(rawStart, rawEnd)
  u.hash = hasEnd ? `t=${start},${end}` : start > 0 ? `t=${start}` : ''
  return u.toString()
}

/** True once playback time has reached (or passed) the clip's end second. */
export function hasReachedClipEnd(currentTime: number, end: number, hasEnd: boolean): boolean {
  return hasEnd && Number.isFinite(currentTime) && currentTime >= end
}

/**
 * A government meeting recorded on archive.org (#5700). Its id in our data is 'ia:<archive.org identifier>', next to the
 * 11-character YouTube ids. It has the same meeting page as any other recording: /meetings/video/ia:<identifier>.
 */

const YT_ID = /^[A-Za-z0-9_-]{11}$/
const ARCHIVE_ID = /^ia:([A-Za-z0-9][A-Za-z0-9._-]{0,199})$/

/** The archive.org identifier in one of our recording ids, or null when the recording is not on archive.org. */
export function archiveIdentifier(videoId: string | null | undefined): string | null {
  return ARCHIVE_ID.exec(videoId ?? '')?.[1] ?? null
}

/** A recording with a page of its own that we can play: a YouTube video or an archive.org one. */
export function isRecordingId(videoId: string | null | undefined): videoId is string {
  return !!videoId && (YT_ID.test(videoId) || ARCHIVE_ID.test(videoId))
}

/** Our recording id for an archive.org page, or null for any other URL. */
export function archiveVideoId(url: string | null | undefined): string | null {
  const id = /^https?:\/\/(?:www\.)?archive\.org\/(?:details|embed)\/([^/?#]+)/.exec(url ?? '')?.[1]
  return id && ARCHIVE_ID.test(`ia:${id}`) ? `ia:${id}` : null
}

const startQuery = (seconds: number | null | undefined) =>
  seconds != null && Number.isFinite(seconds) && seconds > 0 ? `?start=${Math.floor(seconds)}` : ''

/** The recording's own page on archive.org, at a moment when one is given. */
export function archivePageAt(identifier: string, seconds?: number | null): string {
  return `https://archive.org/details/${identifier}${startQuery(seconds)}`
}

/** archive.org's own player, for a recording with no file we can play. */
export function archiveEmbedAt(identifier: string, seconds?: number | null): string {
  return `https://archive.org/embed/${identifier}${startQuery(seconds)}`
}

export interface ArchiveFile {
  name?: string
  source?: string
  private?: string | boolean
}

/** The file to play: the smaller copy archive.org makes for browsers, else the uploader's own MP4. Null when it has none. */
export function playableFile(identifier: string, files: ArchiveFile[] | null | undefined): string | null {
  const mp4 = (files ?? []).filter((f) => /\.mp4$/i.test(f.name ?? '') && String(f.private) !== 'true')
  const name = (mp4.find((f) => f.source === 'derivative') ?? mp4[0])?.name
  return name ? `https://archive.org/download/${identifier}/${name.split('/').map(encodeURIComponent).join('/')}` : null
}

export async function fetchPlayableFile(identifier: string): Promise<string | null> {
  const res = await fetch(`https://archive.org/metadata/${identifier}/files`)
  if (!res.ok) throw new Error(`HTTP ${res.status}`)
  return playableFile(identifier, ((await res.json()) as { result?: ArchiveFile[] }).result)
}

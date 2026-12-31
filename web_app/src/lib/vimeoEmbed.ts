// A recording on Vimeo (#5915), played in Vimeo's own player. Nothing is downloaded or re-hosted.

/** The video's number, and the key Vimeo puts after it for an unlisted video; null for any other address. */
function vimeoVideo(url: string | null | undefined): { id: string; key: string | null } | null {
  if (!url) return null
  try {
    const u = new URL(url)
    if (u.protocol !== 'https:' && u.protocol !== 'http:') return null
    const host = u.hostname.toLowerCase().replace(/^www\./, '')
    const path = host === 'vimeo.com' ? u.pathname : host === 'player.vimeo.com' ? u.pathname.replace(/^\/video/, '') : ''
    const m = /^\/(\d+)(?:\/([0-9a-f]+))?\/?$/i.exec(path)
    return m ? { id: m[1], key: m[2] ?? u.searchParams.get('h') } : null
  } catch {
    return null
  }
}

/** The address of Vimeo's player for a recording, starting at `startSeconds`; null when it isn't a Vimeo video. */
export function vimeoEmbedUrl(url: string | null | undefined, startSeconds?: number | null): string | null {
  const video = vimeoVideo(url)
  if (!video) return null
  const q = new URLSearchParams({ dnt: '1' })
  if (video.key) q.set('h', video.key)
  const at = startSeconds != null && startSeconds > 0 ? `#t=${Math.floor(startSeconds)}s` : ''
  return `https://player.vimeo.com/video/${video.id}?${q}${at}`
}

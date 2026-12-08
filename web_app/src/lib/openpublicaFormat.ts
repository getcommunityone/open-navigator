// Formatting helpers for Open Publica meeting pages (#2191).

export function fmtDate(iso: string | null): string {
  if (!iso) return ''
  const d = new Date(`${iso}T00:00:00`)
  return Number.isNaN(d.getTime())
    ? ''
    : d.toLocaleDateString('en-US', { month: 'long', day: 'numeric', year: 'numeric' })
}

export function fmtClock(s: number | null): string {
  if (s == null || !Number.isFinite(s)) return ''
  const t = Math.max(0, Math.floor(s))
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const sec = t % 60
  const mm = String(m).padStart(h ? 2 : 1, '0')
  return `${h ? `${h}:` : ''}${mm}:${String(sec).padStart(2, '0')}`
}

export function youtubeAt(videoId: string, s: number | null): string {
  const t = s != null && Number.isFinite(s) ? `&t=${Math.floor(s)}s` : ''
  return `https://www.youtube.com/watch?v=${encodeURIComponent(videoId)}${t}`
}

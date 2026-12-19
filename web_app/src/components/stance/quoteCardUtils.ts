import type { Stance } from '../../utils/boxSplit'
import { labelOn } from '../../utils/folioRamp'
import { stanceGroupColor } from '../home/storyColors'
import { clockTime, youtubeVideoId } from '../../lib/youtubeEmbed'

/** The recording's YouTube id: the one given, else the first YouTube URL's (#1108). Null when there is no YouTube recording. */
export function resolveVideoId(videoId: string | null | undefined, ...urls: (string | null | undefined)[]): string | null {
  if (videoId && /^[A-Za-z0-9_-]{11}$/.test(videoId)) return videoId
  for (const u of urls) {
    const id = youtubeVideoId(u)
    if (id) return id
  }
  return null
}

/** Strictly accept https://archive.org/ media URLs (#3064). Rejects http:, javascript:, and other hosts. */
export function safeArchiveMediaUrl(url: string | null | undefined): string | null {
  if (!url) return null
  const trimmed = url.trim()
  if (!trimmed.startsWith('https://archive.org/')) return null
  try {
    const u = new URL(trimmed)
    return u.protocol === 'https:' && u.hostname === 'archive.org' ? u.toString() : null
  } catch {
    return null
  }
}

/** An archive.org media URL with optional W3C media fragment `#t=<secs>` for direct playback seeking (#3064). */
export function archiveMediaSrc(url: string | null | undefined, startSeconds: number | null | undefined): string | null {
  const safe = safeArchiveMediaUrl(url)
  if (!safe) return null
  if (startSeconds != null && Number.isFinite(startSeconds) && startSeconds > 0) {
    const base = safe.split('#', 1)[0]!
    return `${base}#t=${Math.floor(startSeconds)}`
  }
  return safe
}

/** True when the archive.org URL looks like an audio-only file rather than a video container (#3064). */
export function isArchiveAudioOnly(url: string | null | undefined): boolean {
  const safe = safeArchiveMediaUrl(url)
  if (!safe) return false
  return /\.(mp3|m4a|ogg|oga|wav|opus|flac)(?:[?#]|$)/i.test(safe)
}

/** Seconds from a YouTube URL's `t=` / `start=` ("7747", "7747s", "2h9m7s"), or null when it has none. */
export function startFromUrl(url: string | null | undefined): number | null {
  if (!url) return null
  let u: URL
  try {
    u = new URL(url)
  } catch {
    return null
  }
  const t = u.searchParams.get('t') ?? u.searchParams.get('start')
  if (!t) return null
  if (/^\d+s?$/.test(t)) return parseInt(t, 10)
  const m = t.match(/^(?:(\d+)h)?(?:(\d+)m)?(?:(\d+)s)?$/)
  if (!m || !(m[1] || m[2] || m[3])) return null
  return Number(m[1] ?? 0) * 3600 + Number(m[2] ?? 0) * 60 + Number(m[3] ?? 0)
}

/** The play button's label: "Hear it at 4:07" at a known moment, else "Play recording". */
export function playLabel(startSeconds: number | null | undefined): string {
  return startSeconds != null && Number.isFinite(startSeconds) && startSeconds > 0 ? `Hear it at ${clockTime(startSeconds)}` : 'Play recording'
}

/** "May 7, 2026" from an ISO date (or datetime); null when missing or unreadable. */
export function quoteDate(iso: string | null | undefined): string | null {
  if (!iso) return null
  const d = new Date(`${iso.slice(0, 10)}T12:00:00`)
  return Number.isNaN(d.getTime()) ? null : d.toLocaleDateString('en-US', { month: 'short', day: 'numeric', year: 'numeric' })
}

const MONTHS = ['january', 'february', 'march', 'april', 'may', 'june', 'july', 'august', 'september', 'october', 'november', 'december']

/**
 * True when a meeting title already holds the meeting's date (#2979) in a common written form: "Apr 21, 2026",
 * "April 21st, 2026", "21 April 2026", "4/21/2026", "04-21-26", "2026-04-21" or "2026.04.21". False when either is missing.
 */
export function titleHasDate(title: string | null | undefined, iso: string | null | undefined): boolean {
  if (!title || !iso) return false
  const m = iso.match(/^(\d{4})-(\d{2})-(\d{2})/)
  if (!m) return false
  const [y, mo, d] = [Number(m[1]), Number(m[2]), Number(m[3])]
  if (mo < 1 || mo > 12 || d < 1 || d > 31) return false
  const t = title.toLowerCase()
  const name = MONTHS[mo - 1]!
  // The month's name, full or cut to three letters (Sept too), with or without a full stop.
  const month = `(?:${name}|${name.slice(0, 3)}${name === 'september' ? '|sept' : ''})\\.?`
  const day = `0?${d}(?:st|nd|rd|th)?`
  const yy = String(y).slice(2)
  const patterns = [
    `\\b${month}\\s+${day},?\\s+${y}\\b`, // Apr 21, 2026
    `\\b${day}\\s+(?:of\\s+)?${month},?\\s+${y}\\b`, // 21 April 2026
    `(?<!\\d)0?${mo}[/.-]0?${d}[/.-](?:${y}|${yy})(?!\\d)`, // 4/21/2026, 04-21-26
    `(?<!\\d)${y}[/.-]0?${mo}[/.-]0?${d}(?!\\d)`, // 2026-04-21
  ]
  return patterns.some((p) => new RegExp(p).test(t))
}

/** The card's date beside a meeting title (#2979): `quoteDate`, or null when the title already holds that date. */
export function dateBesideTitle(iso: string | null | undefined, title: string | null | undefined): string | null {
  return titleHasDate(title, iso) ? null : quoteDate(iso)
}

/** The meeting's AI summary as served, trimmed; null when there is none (#1124). Never a stand-in line. */
export function aiSummary(text: string | null | undefined): string | null {
  const t = (text ?? '').replace(/\s+/g, ' ').trim()
  return t || null
}

/**
 * The meeting page link with the story's scope carried over (#1124; CLAUDE.md, scope travels in the URL): `?state=GA&city=…`
 * appended to the app route the API serves. Only an in-app path ("/meetings/123") is accepted; anything else gives null.
 */
export function scopedMeetingHref(url: string | null | undefined, scope: { state?: string | null; city?: string | null } = {}): string | null {
  if (!url || !url.startsWith('/') || url.startsWith('//')) return null
  const [path, query = ''] = url.split('?', 2)
  const params = new URLSearchParams(query)
  if (scope.state) params.set('state', scope.state)
  if (scope.city) params.set('city', scope.city)
  const qs = params.toString()
  return qs ? `${path}?${qs}` : path!
}

/** The position chip's words: the same ones the story screens and the map key use. */
export const POSITION_CHIP_LABEL: Record<Stance, string> = {
  for: 'Spoke for',
  against: 'Spoke against',
  question: 'Asked a question',
  neutral: 'Took no side',
}

/** #2457: the lead of the reason line under a side ("Against, because:"). Only a side someone took has a reason; asking a
 *  question or taking no side gets no line. */
const STANCE_REASON_LEAD: Partial<Record<Stance, string>> = {
  for: 'For, because:',
  against: 'Against, because:',
}

/** #2457: the reason line's parts, or null. The words are the speaker's own (served `stance_evidence`, verbatim from the
 *  transcript); with no side, a side that has no reason, or no words on record, there is no line and nothing is made up. */
export function stanceReason(
  side: Stance | null | undefined,
  evidence: string | null | undefined,
): { lead: string; words: string } | null {
  const lead = side ? STANCE_REASON_LEAD[side] : undefined
  const words = (evidence ?? '').replace(/\s+/g, ' ').trim()
  return lead && words ? { lead, words } : null
}

/** The position chip's fill (the reserved stance colour, from `stanceGroupColor`) and the text colour that reads on it. */
export function positionChipColors(side: Stance): { background: string; color: string } {
  const background = stanceGroupColor(POSITION_CHIP_LABEL[side])!
  return { background, color: labelOn(background) }
}

/** How much of the passage a map quote card shows (#2450): enough to get the gist in about five lines at reading size. */
export const MAP_CARD_EXCERPT_CHARS = 280

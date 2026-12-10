import type { LaunchPreview } from '../../api/batchJobs'

export const MAX_DAYS = 365
export const MAX_VIDEOS_PER_PLACE = 2000

/** A blank box means "no limit" (undefined); a whole number in 1..max is itself; anything else is null (invalid). */
export function parseWindowInput(raw: string, max: number): number | null | undefined {
  const t = raw.trim()
  if (t === '') return undefined
  const v = Number(t)
  if (!Number.isInteger(v) || v < 1 || v > max) return null
  return v
}

const fmt = (v: number) => v.toLocaleString('en-US')

/** The line under the boxes: only counts the API returned, never a stand-in. */
export function previewText(p: {
  valid: boolean
  loading: boolean
  failed: boolean
  captions?: LaunchPreview
  analyze?: LaunchPreview
  n: number
  days?: number
}): string {
  if (!p.valid) {
    return `Enter a whole number: videos per place 1–${MAX_VIDEOS_PER_PLACE}, days 1–${MAX_DAYS}, or leave days blank.`
  }
  if (p.loading) return 'Counting videos…'
  if (p.failed || !p.captions || !p.analyze) return 'Count unavailable.'
  const windowText = p.days
    ? `in the last ${p.days} day${p.days === 1 ? '' : 's'}`
    : 'with no date limit'
  return (
    `Would cover ${fmt(p.captions.videos)} videos in ${fmt(p.captions.jurisdictions)} places ` +
    `${windowText} (up to ${p.n} per place). ` +
    `${fmt(p.analyze.videos)} of them in ${fmt(p.analyze.jurisdictions)} places already have captions for analysis.`
  )
}

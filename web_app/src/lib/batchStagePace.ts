/**
 * The run's pace on a Batch jobs stage row (#3689): "49/hr · done in ~29.1d".
 * Shown on the row itself while the stage runs, so a slow run is visible without expanding it.
 * `effectiveSeconds` is the live seconds-per-file (the median gap, or the open gap once overdue);
 * with no pace yet, or nothing left, it returns null and the row shows no pace.
 */
export function fmtEta(hours: number): string {
  if (!Number.isFinite(hours) || hours <= 0) return '—'
  if (hours < 1) return `${Math.round(hours * 60)}m`
  if (hours < 48) return `${Math.round(hours)}h`
  return `${(hours / 24).toFixed(1)}d`
}

export function stagePaceLabel(done: number, total: number, effectiveSeconds: number | null): string | null {
  if (!effectiveSeconds || !Number.isFinite(effectiveSeconds) || effectiveSeconds <= 0) return null
  const perHour = 3600 / effectiveSeconds
  const rate = perHour >= 10 ? `${Math.round(perHour)}/hr` : `${perHour.toFixed(1)}/hr`
  const left = total - done
  if (!(left > 0)) return rate
  return `${rate} · done in ~${fmtEta((left * effectiveSeconds) / 3600)}`
}

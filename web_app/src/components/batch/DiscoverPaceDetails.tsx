import type { LaunchStepStatus } from '../../api/batchJobs'
import { discoverEtaText, placesPerDay, type DiscoverEtaRow } from './discoverPaceLogic'

function fmtSecs(s?: number | null): string {
  if (s == null || !Number.isFinite(s)) return '—'
  const v = Math.round(s)
  if (v < 60) return `${v}s`
  const m = Math.floor(v / 60)
  const r = v % 60
  return r ? `${m}m ${r}s` : `${m}m`
}

/**
 * The expanded Discover row's timing (#4593), in place of the per-file numbers other stages show: seconds per place
 * and the last place finished (from the running log), places searched a day, and the ETA with its reason.
 */
export function DiscoverPaceDetails({
  row,
  step,
  ago,
}: {
  row: DiscoverEtaRow
  step?: Pick<LaunchStepStatus, 'seconds_per_place' | 'last_place' | 'last_place_at'>
  ago: (iso?: string) => string | null
}) {
  const perDay = placesPerDay(row)
  const { eta, left, note, siteLine, searchLine } = discoverEtaText(row)
  return (
    <>
      <span data-testid="discover-per-place">
        avg <b className="text-slate-800">{fmtSecs(step?.seconds_per_place)}</b>/place
        {perDay != null ? ` · ${perDay.toLocaleString('en-US')} searched a day` : ''}
      </span>
      {siteLine ? (
        <span data-testid="discover-site-checked">{siteLine}</span>
      ) : null}
      {searchLine ? (
        <span data-testid="discover-waiting-search" title={note || undefined}>
          {searchLine}
          {note ? <span className="ml-1 text-slate-500">({note})</span> : null}
        </span>
      ) : (
        <span data-testid="discover-eta" title={note || undefined}>
          ETA <b className="text-slate-800">{eta}</b> for {left}
          {note ? <span className="ml-1 text-slate-500">({note})</span> : null}
        </span>
      )}
      <span>
        last place: <b className="text-slate-800">{step?.last_place || '—'}</b>
        {step?.last_place_at ? ` · ${ago(step.last_place_at) ?? ''}` : ''}
      </span>
    </>
  )
}

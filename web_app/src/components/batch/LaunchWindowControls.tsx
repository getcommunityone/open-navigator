import { useQuery } from '@tanstack/react-query'
import { fetchLaunchPreview, type BatchCohort } from '../../api/batchJobs'
import { MAX_DAYS, MAX_VIDEOS_PER_PLACE, parseWindowInput, previewText } from './launchWindowLogic'

type Props = {
  nText: string
  daysText: string
  onNText: (v: string) => void
  onDaysText: (v: string) => void
  cohort: BatchCohort
  states: string[]
}

/**
 * "Videos per place (N)" and "Last N days" boxes, plus the count a launch would cover (#2988).
 * The count is read-only (GET /api/batch-jobs/launch-preview); paid steps still need the explicit click.
 */
export default function LaunchWindowControls({
  nText,
  daysText,
  onNText,
  onDaysText,
  cohort,
  states,
}: Props) {
  const n = parseWindowInput(nText, MAX_VIDEOS_PER_PLACE)
  const days = parseWindowInput(daysText, MAX_DAYS)
  const valid = n !== null && days !== null
  const nValue = n ?? 25

  const captions = useQuery({
    queryKey: ['batch-launch-preview', 'captions', cohort, states.join(','), nValue, days ?? 0],
    queryFn: () =>
      fetchLaunchPreview({ step: 'captions', cohort, states, n: nValue, days: days ?? undefined }),
    enabled: valid && states.length > 0,
    staleTime: 60_000,
  })
  const analyze = useQuery({
    queryKey: ['batch-launch-preview', 'analyze', cohort, states.join(','), nValue, days ?? 0],
    queryFn: () =>
      fetchLaunchPreview({ step: 'analyze', cohort, states, n: nValue, days: days ?? undefined }),
    enabled: valid && states.length > 0,
    staleTime: 60_000,
  })

  const box =
    'w-16 rounded-md border bg-white px-1.5 py-1 text-xs font-medium text-slate-700'
  const preview = previewText({
    valid,
    loading: captions.isLoading || analyze.isLoading,
    failed: captions.isError || analyze.isError,
    captions: captions.data,
    analyze: analyze.data,
    n: nValue,
    days: days ?? undefined,
  })

  return (
    <div className="flex flex-wrap items-center gap-2 text-xs text-slate-500">
      <label
        className="flex items-center gap-1"
        title="Videos per place (N): the most each place gets in a run. Applies to the next launch."
      >
        <span className="font-medium">N per place</span>
        <input
          type="number"
          inputMode="numeric"
          min={1}
          max={MAX_VIDEOS_PER_PLACE}
          aria-label="Videos per place (N)"
          value={nText}
          onChange={(e) => onNText(e.target.value)}
          className={`${box} ${n === null ? 'border-rose-400' : 'border-slate-300'}`}
        />
      </label>
      <label
        className="flex items-center gap-1"
        title="Last N days: only videos uploaded (or held) in this window. Blank = no limit. Works together with N per place: the newest N inside the window."
      >
        <span className="font-medium">Last N days</span>
        <input
          type="number"
          inputMode="numeric"
          min={1}
          max={MAX_DAYS}
          placeholder="any"
          aria-label="Last N days"
          value={daysText}
          onChange={(e) => onDaysText(e.target.value)}
          className={`${box} ${days === null ? 'border-rose-400' : 'border-slate-300'}`}
        />
      </label>
      <span role="status" aria-label="Launch preview" className="text-slate-600">
        {preview}
      </span>
    </div>
  )
}

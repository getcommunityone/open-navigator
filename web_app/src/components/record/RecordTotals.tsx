import { useQuery } from '@tanstack/react-query'
import { fetchRecordTotals } from '../../api/sitesTimeline'
import HowCalculated from '../stance/HowCalculated'

/** The kinds of government the totals are split into, in words. A kind not listed here is not shown. */
const KIND_WORDS: Record<string, string> = {
  city: 'cities',
  town: 'towns',
  county: 'counties',
  school_district: 'school districts',
}

const HOW =
  'Governments: cities, towns, counties and school districts with at least one meeting on record, as an agenda, minutes, a video or a transcript. ' +
  'Meeting transcripts: meetings whose words we hold, all years. ' +
  'Officials: people now holding a city, town, county or school board office on record. ' +
  'These count what we have on record, not every government or meeting in the country.'

const CSS = `
.record-totals { margin-top: 12px; color: #1c1917; }
.record-totals dl { display: flex; flex-wrap: wrap; gap: 8px 36px; margin: 0; }
.record-totals dl > div { display: flex; flex-direction: column; }
.record-totals dd { order: -1; margin: 0; font-size: 34px; font-weight: 800; line-height: 1.1; font-variant-numeric: tabular-nums; }
.record-totals dt { margin: 0; font-size: 15px; line-height: 1.3; color: #44403c; }
.record-totals .rt-kinds { margin: 10px 0 0; font-size: 15px; line-height: 1.4; color: #44403c; }
.record-totals[data-tone="dark"], .record-totals[data-tone="dark"] dt { color: #fff; }
.record-totals[data-tone="dark"] .how-calculated-btn { color: #fff; opacity: 1; }
@media (max-width: 639px) {
  .record-totals dl { flex-wrap: nowrap; justify-content: space-between; gap: 10px; }
  .record-totals dd { font-size: 20px; }
  .record-totals dt { font-size: 14px; }
  .record-totals .rt-long { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
}
`

/**
 * How much is on record: governments, meetings and officials (#5815), on the Places page and at the top of Home. One
 * endpoint gives every figure, so the two pages always agree; a figure we can't read isn't drawn, and with none there is
 * nothing here.
 */
export default function RecordTotals({ kinds = false, tone = 'light' }: { /** Also say how many of each kind of government. */ kinds?: boolean; tone?: 'light' | 'dark' }) {
  const { data } = useQuery({
    queryKey: ['coverage', 'totals'],
    queryFn: fetchRecordTotals,
    staleTime: 60 * 60_000,
    retry: 1,
  })
  const figures = [
    { kind: 'local', label: 'governments', value: data?.governments },
    { kind: 'meeting', label: 'transcripts', value: data?.meetings },
    { label: 'local officials', value: data?.officials }, // "local" on phones too: the Officials button counts more (#5888)
  ].filter((f): f is { kind?: string; label: string; value: number } => typeof f.value === 'number' && f.value > 0)
  if (!figures.length) return null
  const split = (data?.governments_by_kind ?? []).filter((k) => KIND_WORDS[k.kind])

  return (
    <div className="record-totals" data-tone={tone} data-testid="record-totals">
      <style>{CSS}</style>
      <dl>
        {figures.map((f, i) => (
          <div key={f.label}>
            <dt>
              {f.kind && <span className="rt-long">{f.kind} </span>}
              {f.label}
              {i === figures.length - 1 && <HowCalculated caption={{ method: HOW, basis: '' }} />}
            </dt>
            <dd>{f.value.toLocaleString('en-US')}</dd>
          </div>
        ))}
      </dl>
      {kinds && split.length > 0 && (
        <p className="rt-kinds" data-testid="record-totals-kinds">
          {split.map((k) => `${k.governments.toLocaleString('en-US')} ${KIND_WORDS[k.kind]}`).join(' · ')}
        </p>
      )}
    </div>
  )
}

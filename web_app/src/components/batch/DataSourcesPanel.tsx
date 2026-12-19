import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { fetchDataSources, refreshDataSource, type DataSourceRow } from '../../api/batchJobs'
import { dumpMonthLabel, formatCount, loadDateLines, pollInterval, refreshState, scheduleLabel } from './dataSourcesLogic'
import TableSkeleton from '../loading/TableSkeleton'

// #1623, #4089: one row per source. Counts and load dates come only from the API; a missing one shows an em dash.
// A source with no load command is only listed: no cost label, Preview or Refresh.

const COST_LABEL: Record<string, string> = { free: 'Free', needs_vpn: 'Needs VPN', needs_key: 'Needs API key', billed: 'Billed' }

const SKELETON_COLUMNS = [
  { head: 'Source' },
  { head: 'Rows' },
  { head: 'Last refreshed' },
  { head: '', align: 'right' as const },
]

export function DataSourcesTable({ rows, onPreview, onRefresh }: {
  rows: DataSourceRow[]
  onPreview: (key: string) => void
  onRefresh: (key: string) => void
}) {
  return (
    <table className="min-w-full text-sm">
      <thead className="text-left text-xs text-slate-500">
        <tr><th className="px-3 py-2">Source</th><th className="px-3 py-2">Rows</th><th className="px-3 py-2">Last refreshed</th><th className="px-3 py-2" /></tr>
      </thead>
      <tbody className="divide-y divide-slate-100">
        {rows.map((s) => {
          const st = refreshState(s)
          return (
          <tr key={s.key} className="align-top">
            <td className="px-3 py-2">
              <div className="font-medium text-slate-900">{s.label}</div>
              {s.refreshable !== false ? (
                <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[11px] text-slate-700">{COST_LABEL[s.cost_class] ?? s.cost_class}</span>
              ) : null}
              {dumpMonthLabel(s.dump_month) ? (
                <span className="ml-1 text-[11px] text-slate-500">{dumpMonthLabel(s.dump_month)}</span>
              ) : null}
              {scheduleLabel(s.schedule, s.schedule_enabled) ? (
                <span className="ml-1 text-[11px] text-slate-500" title="Schedule: on only when SOURCES_SCHEDULE_ENABLED lists this source">
                  {scheduleLabel(s.schedule, s.schedule_enabled)}
                </span>
              ) : null}
            </td>
            <td className="px-3 py-2 tabular-nums text-slate-700">
              {Object.entries(s.rows).map(([t, n]) => (
                <div key={t} title={t}>{formatCount(n)}</div>
              ))}
            </td>
            <td className="whitespace-nowrap px-3 py-2 tabular-nums text-slate-700">
              {loadDateLines(s).map((l) => (
                <div key={l.table} title={l.title}>{l.text}</div>
              ))}
              {s.running ? (
                <div className="text-[11px] text-slate-500">Running…</div>
              ) : s.last_refresh_at ? (
                <div className="text-[11px] text-slate-500">
                  Last run from this page: {new Date(s.last_refresh_at).toLocaleString()} ({s.last_state})
                </div>
              ) : null}
            </td>
            <td className="px-3 py-2 text-right">
              {s.refreshable !== false ? (<>
              <button type="button" className="mr-2 text-xs font-medium text-teal-700 hover:underline" onClick={() => onPreview(s.key)}>
                Preview
              </button>
              <button type="button" aria-label={`Refresh ${s.key}`} disabled={st.disabled}
                onClick={() => onRefresh(s.key)}
                className="rounded bg-teal-700 px-2.5 py-1 text-xs font-medium text-white disabled:opacity-40">
                Refresh
              </button>
              {st.reason ? <div className="mt-1 text-[11px] text-slate-500">{st.reason}</div> : null}
              </>) : null}
            </td>
          </tr>
          )
        })}
      </tbody>
    </table>
  )
}

export default function DataSourcesPanel() {
  const qc = useQueryClient()
  const [preview, setPreview] = useState<{ key: string; commands: string[][] } | null>(null)
  const [error, setError] = useState<string | null>(null)
  // #3542: poll only while a refresh runs or tables are being read again (#4089), and never in a background tab. Launching one invalidates the query.
  const { data, isLoading } = useQuery({
    queryKey: ['batch-data-sources'],
    queryFn: fetchDataSources,
    refetchInterval: (q) => pollInterval(q.state.data),
    refetchIntervalInBackground: false,
  })
  const run = useMutation({
    mutationFn: ({ key, dryRun }: { key: string; dryRun: boolean }) => refreshDataSource(key, dryRun),
    onSuccess: (r, v) => {
      setError(null)
      if (v.dryRun) setPreview({ key: v.key, commands: r.commands })
      else void qc.invalidateQueries({ queryKey: ['batch-data-sources'] })
    },
    onError: (e) => setError((e as Error).message),
  })
  return (
    <section className="rounded-xl border border-slate-200 bg-white shadow-sm">
      <div className="flex items-baseline justify-between border-b border-slate-100 px-4 py-2">
        <h2 className="text-sm font-semibold text-slate-900">Data sources</h2>
        <span className="text-xs text-slate-500">
          C: free {data?.disk_free_gb == null ? '—' : `${data.disk_free_gb} GB`} · launches {data?.launch_enabled ? 'on' : 'off'}
          {data?.pending ? ' · updating counts and dates…' : ''}
        </span>
      </div>
      {isLoading ? (
        <TableSkeleton
          what="the data sources"
          columns={SKELETON_COLUMNS}
          rows={4}
          gridClass="grid grid-cols-[2fr_1fr_1.5fr_auto] items-center gap-3"
          rowHeight={48}
          className="border-0"
        />
      ) : null}
      {error ? <p className="px-4 py-2 text-sm text-red-700">{error}</p> : null}
      {data ? (
        <DataSourcesTable rows={data.sources}
          onPreview={(key) => run.mutate({ key, dryRun: true })}
          onRefresh={(key) => run.mutate({ key, dryRun: false })} />
      ) : null}
      {preview ? (
        <pre className="m-4 overflow-x-auto rounded bg-slate-50 p-3 text-xs text-slate-700">
          {`${preview.key}:\n` + preview.commands.map((c) => c.join(' ')).join('\n')}
        </pre>
      ) : null}
    </section>
  )
}

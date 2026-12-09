/**
 * /admin/data-requests — our requests to data publishers (#2579), API access requests and tech grants (#2869).
 * Each row is a GitHub issue labelled `data-request`; the owner sends every request.
 */
import { useQuery } from '@tanstack/react-query'
import { useSearchParams } from 'react-router-dom'
import {
  fetchDataRequests,
  type DataRequest,
  type DataRequestKind,
  type DataRequestStatus,
} from '../api/dataRequests'

const DRIVE_FOLDER = 'https://drive.google.com/drive/folders/1jyR4TxF3ru8nAVsI6D9IwvcXG5fiuVpJ'

const STATUS_LABEL: Record<DataRequestStatus, string> = {
  drafted: 'Drafted',
  sent: 'Sent',
  replied: 'Replied',
  granted: 'Granted',
  declined: 'Declined',
  referred: 'Referred elsewhere',
  bounced: 'Bounced',
  no_contact: 'No contact',
  unknown: 'Unknown',
}

export const KIND_LABEL: Record<DataRequestKind, string> = {
  data: 'Data',
  api: 'API access',
  grant: 'Tech grant',
}

const KIND_FILTERS: { value: DataRequestKind | ''; label: string }[] = [
  { value: '', label: 'All' },
  { value: 'data', label: 'Data' },
  { value: 'api', label: 'API access' },
  { value: 'grant', label: 'Tech grants' },
]

const REPO_ISSUES = 'https://github.com/getcommunityone/open-navigator/issues/'

/** A YYYY-MM-DD date shown as is; missing is a dash. */
export function DayCell({ day, open, today }: { day: string | null; open: boolean; today: string }) {
  if (!day) return <>—</>
  const overdue = open && day < today
  return overdue ? (
    <span className="text-red-700">
      {day} <span className="font-medium">overdue</span>
    </span>
  ) : (
    <>{day}</>
  )
}

/** Today's local date as YYYY-MM-DD. */
function localToday(): string {
  const d = new Date()
  const p = (n: number) => String(n).padStart(2, '0')
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`
}

export function filterByKind(rows: DataRequest[], kind: string | null): DataRequest[] {
  return kind === 'data' || kind === 'api' || kind === 'grant' ? rows.filter((r) => r.kind === kind) : rows
}

function errorText(err: unknown): string {
  const e = err as { message?: string; response?: { data?: { detail?: unknown } } } | undefined
  const detail = e?.response?.data?.detail
  if (typeof detail === 'string') return detail
  return e?.message ?? 'Something went wrong.'
}

function fmtDate(iso: string): string {
  const d = new Date(iso)
  return Number.isNaN(d.getTime()) ? '—' : d.toLocaleDateString()
}

export default function DataRequestsAdminPage() {
  const [params, setParams] = useSearchParams()
  const kind = params.get('kind')
  const today = localToday()
  const { data, isLoading, isError, error } = useQuery({
    queryKey: ['admin', 'data-requests'],
    queryFn: fetchDataRequests,
  })

  return (
    <div className="space-y-3 text-sm text-slate-800">
      <p>
        Drafts live in the{' '}
        <a className="text-sky-700 underline" href={DRIVE_FOLDER} target="_blank" rel="noreferrer">
          Drive folder
        </a>{' '}
        and the owner sends each one. To record a send or reply, change the issue&apos;s label and add a
        dated comment.
      </p>

      <div role="group" aria-label="Type" className="flex flex-wrap gap-1">
        {KIND_FILTERS.map((f) => {
          const on = (kind ?? '') === f.value
          return (
            <button
              key={f.value || 'all'}
              type="button"
              aria-pressed={on}
              className={`rounded border px-2 py-0.5 ${on ? 'border-sky-700 bg-sky-50 text-sky-800' : 'border-stone-300 bg-white'}`}
              onClick={() => {
                const next = new URLSearchParams(params)
                if (f.value) next.set('kind', f.value)
                else next.delete('kind')
                setParams(next, { replace: true })
              }}
            >
              {f.label}
            </button>
          )
        })}
      </div>

      {isLoading && <p>Loading data requests…</p>}
      {isError && (
        <p role="alert" className="text-red-700">
          Could not load data requests: {errorText(error)}
        </p>
      )}
      {data && filterByKind(data.requests, kind).length === 0 && <p>No requests of this type yet.</p>}

      {data && filterByKind(data.requests, kind).length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-stone-300 bg-white">
          <table className="min-w-full text-left text-xs sm:text-sm">
            <thead className="bg-stone-100 text-slate-700">
              <tr>
                <th className="px-2 py-1.5">Type</th>
                <th className="px-2 py-1.5">Organization</th>
                <th className="px-2 py-1.5">Program / source</th>
                <th className="px-2 py-1.5">Send to</th>
                <th className="px-2 py-1.5">Status</th>
                <th className="px-2 py-1.5">Requested</th>
                <th className="px-2 py-1.5">Expected reply</th>
                <th className="px-2 py-1.5">Renewal</th>
                <th className="px-2 py-1.5">Value</th>
                <th className="px-2 py-1.5">Updated</th>
                <th className="px-2 py-1.5">Links</th>
              </tr>
            </thead>
            <tbody>
              {filterByKind(data.requests, kind).map((r) => (
                <tr key={r.number} className="border-t border-stone-200 align-top">
                  <td className="px-2 py-1.5 whitespace-nowrap">{KIND_LABEL[r.kind] ?? r.kind}</td>
                  <td className="px-2 py-1.5">{r.organization ?? r.title}</td>
                  <td className="px-2 py-1.5">
                    {r.source_url ? (
                      <a className="text-sky-700 underline" href={r.source_url} target="_blank" rel="noreferrer">
                        {r.source ?? r.source_url}
                      </a>
                    ) : (
                      (r.source ?? '—')
                    )}
                  </td>
                  <td className="px-2 py-1.5">{r.send_to ?? '—'}</td>
                  <td className="px-2 py-1.5 whitespace-nowrap">
                    {STATUS_LABEL[r.status]}
                    {r.granted_on && <span className="text-slate-500"> {r.granted_on}</span>}
                  </td>
                  <td className="px-2 py-1.5 whitespace-nowrap">{r.requested_on ?? '—'}</td>
                  <td className="px-2 py-1.5 whitespace-nowrap">
                    <DayCell
                      day={r.expected_on}
                      open={r.state === 'open' && (r.status === 'sent' || r.status === 'replied')}
                      today={today}
                    />
                  </td>
                  <td className="px-2 py-1.5 whitespace-nowrap">
                    <DayCell day={r.renews_on} open={r.state === 'open'} today={today} />
                  </td>
                  <td className="px-2 py-1.5">{r.value ?? '—'}</td>
                  <td className="px-2 py-1.5 whitespace-nowrap">{fmtDate(r.updated_at)}</td>
                  <td className="px-2 py-1.5 whitespace-nowrap">
                    <a className="text-sky-700 underline" href={r.url} target="_blank" rel="noreferrer">
                      Issue
                    </a>
                    {r.draft_url && (
                      <>
                        {' · '}
                        <a className="text-sky-700 underline" href={r.draft_url} target="_blank" rel="noreferrer">
                          Draft
                        </a>
                      </>
                    )}
                    {(r.related ?? []).map((n) => (
                      <span key={n}>
                        {' · '}
                        <a className="text-sky-700 underline" href={`${REPO_ISSUES}${n}`} target="_blank" rel="noreferrer">
                          #{n}
                        </a>
                      </span>
                    ))}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}

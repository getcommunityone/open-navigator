/**
 * /admin/data-requests — our requests to data publishers (#2579).
 * Each row is a GitHub issue labelled `data-request`; the owner sends every request.
 */
import { useQuery } from '@tanstack/react-query'
import { fetchDataRequests, type DataRequestStatus } from '../api/dataRequests'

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

      {isLoading && <p>Loading data requests…</p>}
      {isError && (
        <p role="alert" className="text-red-700">
          Could not load data requests: {errorText(error)}
        </p>
      )}
      {data && data.requests.length === 0 && <p>No data requests yet.</p>}

      {data && data.requests.length > 0 && (
        <div className="overflow-x-auto rounded-lg border border-stone-300 bg-white">
          <table className="min-w-full text-left text-xs sm:text-sm">
            <thead className="bg-stone-100 text-slate-700">
              <tr>
                <th className="px-2 py-1.5">Organization</th>
                <th className="px-2 py-1.5">Source</th>
                <th className="px-2 py-1.5">Send to</th>
                <th className="px-2 py-1.5">Status</th>
                <th className="px-2 py-1.5">Updated</th>
                <th className="px-2 py-1.5">Links</th>
              </tr>
            </thead>
            <tbody>
              {data.requests.map((r) => (
                <tr key={r.number} className="border-t border-stone-200 align-top">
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
                  <td className="px-2 py-1.5">{STATUS_LABEL[r.status]}</td>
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

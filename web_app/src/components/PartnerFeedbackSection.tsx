import { useEffect, useState, type FormEvent } from 'react'
import api from '../lib/api'
import { NEUTRAL_LINE } from '../utils/neutralLine'

export type PartnerKind = 'researcher' | 'official' | 'legislature'
export type FeedbackStatus = 'received' | 'logged' | 'fixed' | 'rejected'

export interface PartnerFeedbackItem {
  partner_feedback_id: number
  partner_kind: PartnerKind
  about_path: string
  body: string
  status: FeedbackStatus
  github_issue_number: number | null
  created_at: string
}

const PARTNER_KIND_LABELS: Record<PartnerKind, string> = {
  researcher: 'Researcher',
  official: 'Local official',
  legislature: 'Legislature',
}

export function feedbackStatusLabel(item: Pick<PartnerFeedbackItem, 'status' | 'github_issue_number'>): string {
  if (item.status === 'logged' && item.github_issue_number != null) {
    return `Logged as #${item.github_issue_number}`
  }
  if (item.status === 'fixed') return 'Fixed'
  if (item.status === 'rejected') return 'Closed without logging'
  return 'Received'
}

const GITHUB_ISSUES_BASE = 'https://github.com/getcommunityone/open-navigator/issues'

/**
 * Signed-in partner feedback form and status list on `/profile` (#4770).
 * Feedback is stored privately for review before any public GitHub issue is created;
 * the partner's email and name are never included in any public issue.
 */
export default function PartnerFeedbackSection({
  initialItems = [],
}: {
  initialItems?: PartnerFeedbackItem[]
}) {
  const [items, setItems] = useState<PartnerFeedbackItem[]>(initialItems)
  const [partnerKind, setPartnerKind] = useState<PartnerKind>('researcher')
  const [aboutPath, setAboutPath] = useState('/partners')
  const [body, setBody] = useState('')
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    api
      .get<PartnerFeedbackItem[]>('/partners/feedback')
      .then((res) => {
        if (active && Array.isArray(res.data)) setItems(res.data)
      })
      .catch(() => {
        // Leave existing list empty if the endpoint is unavailable.
      })
    return () => {
      active = false
    }
  }, [])

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setSubmitting(true)
    setError(null)
    setNotice(null)
    try {
      const res = await api.post<PartnerFeedbackItem>('/partners/feedback', {
        partner_kind: partnerKind,
        about_path: aboutPath.trim(),
        body: body.trim(),
      })
      setItems((prev) => [res.data, ...prev])
      setBody('')
      setNotice('Feedback received. A reviewer will read it before anything is posted publicly.')
    } catch {
      setError('We could not save your feedback. Use a page path starting with / and at least 10 characters.')
    } finally {
      setSubmitting(false)
    }
  }

  return (
    <section className="bg-white rounded-lg shadow-md p-6 mt-6" aria-labelledby="partner-feedback-heading">
      <h2 id="partner-feedback-heading" className="text-xl font-bold mb-2" style={{ color: '#354F52' }}>
        Partner feedback
      </h2>
      <p className="text-sm text-gray-700 mb-2">
        Send feedback about a page or dataset. It is stored privately until a person reviews it. Your name and email
        are never included in any public GitHub issue.
      </p>
      <p className="text-xs text-gray-600 mb-4" data-neutral-line="">
        {NEUTRAL_LINE}
      </p>

      <form onSubmit={handleSubmit} className="space-y-3 max-w-2xl">
        <div className="flex flex-wrap gap-3">
          <div>
            <label htmlFor="pf-kind" className="block text-sm font-medium text-gray-800">
              Partner group
            </label>
            <select
              id="pf-kind"
              value={partnerKind}
              onChange={(e) => setPartnerKind(e.target.value as PartnerKind)}
              className="mt-1 rounded-md border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900"
            >
              {(Object.keys(PARTNER_KIND_LABELS) as PartnerKind[]).map((kind) => (
                <option key={kind} value={kind}>
                  {PARTNER_KIND_LABELS[kind]}
                </option>
              ))}
            </select>
          </div>
          <div className="flex-1 min-w-[200px]">
            <label htmlFor="pf-path" className="block text-sm font-medium text-gray-800">
              Page path
            </label>
            <input
              id="pf-path"
              type="text"
              required
              value={aboutPath}
              onChange={(e) => setAboutPath(e.target.value)}
              placeholder="/jurisdiction/0177256"
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            />
          </div>
        </div>

        <div>
          <label htmlFor="pf-body" className="block text-sm font-medium text-gray-800">
            Feedback
          </label>
          <textarea
            id="pf-body"
            required
            minLength={10}
            maxLength={5000}
            rows={3}
            value={body}
            onChange={(e) => setBody(e.target.value)}
            placeholder="Describe what needs review or correction."
            className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
          />
        </div>

        <button
          type="submit"
          disabled={submitting}
          className="rounded-md px-4 py-2 text-sm font-medium text-white disabled:opacity-60"
          style={{ backgroundColor: '#354F52' }}
        >
          {submitting ? 'Sending…' : 'Send feedback'}
        </button>

        {error && (
          <p role="alert" className="text-sm text-red-700">
            {error}
          </p>
        )}
        {notice && (
          <p role="status" className="text-sm text-teal-800">
            {notice}
          </p>
        )}
      </form>

      {items.length > 0 && (
        <div className="mt-6">
          <h3 className="text-sm font-semibold text-gray-900 mb-2">Your feedback</h3>
          <ul className="divide-y divide-gray-200 border border-gray-200 rounded-md">
            {items.map((item) => (
              <li key={item.partner_feedback_id} className="p-3 text-sm">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-medium text-gray-900">
                    {PARTNER_KIND_LABELS[item.partner_kind]} · <code>{item.about_path}</code>
                  </span>
                  <span className="rounded bg-gray-100 px-2 py-0.5 text-xs font-medium text-gray-800">
                    {item.github_issue_number != null && (item.status === 'logged' || item.status === 'fixed') ? (
                      <a
                        href={`${GITHUB_ISSUES_BASE}/${item.github_issue_number}`}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="underline"
                      >
                        {item.status === 'fixed'
                          ? `Fixed (#${item.github_issue_number})`
                          : feedbackStatusLabel(item)}
                      </a>
                    ) : (
                      feedbackStatusLabel(item)
                    )}
                  </span>
                </div>
                <p className="mt-1 text-gray-700">{item.body}</p>
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  )
}

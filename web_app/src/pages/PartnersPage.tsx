import { useState } from 'react'
import { Link } from 'react-router-dom'
import { SIGN_IN_PROVIDERS } from '../components/FollowTargetButton'
import { useAuth } from '../contexts/AuthContext'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import api from '../lib/api'
import { CONTACT_EMAIL, contactMailto } from '../utils/contact'
import { NEUTRAL_LINE } from '../utils/neutralLine'

export const PARTNERS_TITLE = 'Partners'

export type PartnerKind = 'researcher' | 'official' | 'legislature'

interface PartnerApiKeyCreated {
  partner_api_key_id: number
  api_key: string
}

export const PARTNER_OFFER_EQUAL_LINE =
  'Every local official and every legislature receives the same offer in the same words.'
export const PARTNER_NOT_ENDORSEMENT_LINE = 'A partnership is not an endorsement.'
export const DATA_ACCESS_LINE =
  'Data access: an API key to read public records we publish. Each key is shown once, and only its SHA-256 hash is stored.'

const PARTNER_KIND_LABELS: Record<PartnerKind, string> = {
  researcher: 'Researcher',
  official: 'Local official',
  legislature: 'Legislature',
}

/**
 * `/partners` (#4768): plain, neutral offers for researchers, local officials and legislatures.
 * Linked from the footer only; every official and legislature gets the same offer in the same words.
 */
export default function PartnersPage() {
  const { isAuthenticated, isLoading: authLoading, login } = useAuth()
  const providers = useOfferedProviders(SIGN_IN_PROVIDERS, (p) => p.id)
  const returnTo = typeof window !== 'undefined' ? window.location.href : '/partners'
  const [partnerKind, setPartnerKind] = useState<PartnerKind>('researcher')
  const [createdKey, setCreatedKey] = useState<PartnerApiKeyCreated | null>(null)
  const [submitting, setSubmitting] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [copied, setCopied] = useState(false)

  async function handleCreateKey() {
    setSubmitting(true)
    setError(null)
    setCopied(false)
    setCreatedKey(null)
    try {
      const res = await api.post<PartnerApiKeyCreated>('/partners/api-key', {
        partner_kind: partnerKind,
      })
      setCreatedKey(res.data)
    } catch {
      setError('We could not create an API key right now. Please try again.')
    } finally {
      setSubmitting(false)
    }
  }

  async function handleCopy() {
    if (!createdKey) return
    try {
      await navigator.clipboard.writeText(createdKey.api_key)
      setCopied(true)
    } catch {
      setCopied(false)
    }
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-10 text-slate-800">
      <h1 className="text-3xl font-bold text-slate-900">{PARTNERS_TITLE}</h1>
      <p className="mt-4 text-base">
        Researchers, local officials and legislatures can work with CommunityOne on public records and data access.
      </p>
      <p className="mt-3 text-sm text-slate-700" data-neutral-line="">
        {NEUTRAL_LINE}
      </p>
      <p className="mt-2 text-sm text-slate-700">
        {PARTNER_NOT_ENDORSEMENT_LINE} {PARTNER_OFFER_EQUAL_LINE}
      </p>

      <section className="mt-8" aria-labelledby="researchers">
        <h2 id="researchers" className="text-xl font-semibold text-slate-900">
          Researchers
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-6">
          <li>{DATA_ACCESS_LINE}</li>
          <li>Method review: review how we count and classify public meetings and records.</li>
          <li>Verified profile: request a verified researcher profile tied to your institution.</li>
        </ul>
        <p className="mt-3">
          How to start: sign in to create a data access API key below, or write to{' '}
          <a href={contactMailto('Research partnership')} className="underline">
            {CONTACT_EMAIL}
          </a>{' '}
          or <Link to="/chat" className="underline">Chat &amp; Contact</Link>.
        </p>
      </section>

      <section className="mt-8" aria-labelledby="officials">
        <h2 id="officials" className="text-xl font-semibold text-slate-900">
          Local officials
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-6">
          <li>Review of your place&apos;s pages: review the record we publish for your city, county or district and flag corrections.</li>
          <li>{DATA_ACCESS_LINE}</li>
        </ul>
        <p className="mt-3 text-sm text-slate-700">{PARTNER_OFFER_EQUAL_LINE}</p>
        <p className="mt-3">
          How to start: sign in to create a data access API key below, or write to{' '}
          <a href={contactMailto('Local official partnership')} className="underline">
            {CONTACT_EMAIL}
          </a>{' '}
          or <Link to="/chat" className="underline">Chat &amp; Contact</Link>.
        </p>
      </section>

      <section className="mt-8" aria-labelledby="legislatures">
        <h2 id="legislatures" className="text-xl font-semibold text-slate-900">
          Legislatures
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-6">
          <li>Review of your bill pages: review the record we publish for your bills and flag corrections.</li>
          <li>{DATA_ACCESS_LINE}</li>
        </ul>
        <p className="mt-3 text-sm text-slate-700">{PARTNER_OFFER_EQUAL_LINE}</p>
        <p className="mt-3">
          How to start: sign in to create a data access API key below, or write to{' '}
          <a href={contactMailto('Legislature partnership')} className="underline">
            {CONTACT_EMAIL}
          </a>{' '}
          or <Link to="/chat" className="underline">Chat &amp; Contact</Link>.
        </p>
      </section>

      <section className="mt-10 rounded-lg border border-slate-200 bg-slate-50 p-6" aria-labelledby="api-key">
        <h2 id="api-key" className="text-xl font-semibold text-slate-900">
          Create a data access API key
        </h2>
        <p className="mt-2 text-sm text-slate-700">
          Each key is shown once. We store only its SHA-256 hash and never save the key itself.
        </p>

        {authLoading ? (
          <p className="mt-4 text-sm text-slate-600">Checking sign-in status…</p>
        ) : !isAuthenticated ? (
          <div className="mt-4">
            <p className="text-sm text-slate-700">Sign in to create a partner API key.</p>
            <div className="mt-3 flex flex-wrap gap-2">
              {providers.map((p) => (
                <button
                  key={p.id}
                  type="button"
                  onClick={() => login(p.id, returnTo)}
                  className="rounded-md border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-100"
                >
                  Continue with {p.name}
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mt-4 space-y-4">
            <div>
              <label htmlFor="partner-kind" className="block text-sm font-medium text-slate-800">
                Partner group
              </label>
              <select
                id="partner-kind"
                value={partnerKind}
                onChange={(e) => setPartnerKind(e.target.value as PartnerKind)}
                className="mt-1 rounded-md border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900"
              >
                {(Object.keys(PARTNER_KIND_LABELS) as PartnerKind[]).map((kind) => (
                  <option key={kind} value={kind}>
                    {PARTNER_KIND_LABELS[kind]}
                  </option>
                ))}
              </select>
            </div>

            <button
              type="button"
              onClick={handleCreateKey}
              disabled={submitting}
              className="rounded-md bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting ? 'Creating key…' : 'Create API key'}
            </button>

            {error && (
              <p role="alert" className="text-sm text-red-700">
                {error}
              </p>
            )}

            {createdKey && (
              <div className="rounded-md border border-amber-300 bg-amber-50 p-4" data-testid="partner-api-key-result">
                <p className="text-sm font-medium text-slate-900">
                  Copy this key now. It is shown once, and only its hash is stored.
                </p>
                <div className="mt-2 flex flex-wrap items-center gap-2">
                  <code className="break-all rounded bg-white px-2 py-1 text-sm text-slate-900 border border-slate-200">
                    {createdKey.api_key}
                  </code>
                  <button
                    type="button"
                    onClick={handleCopy}
                    className="rounded border border-slate-300 bg-white px-3 py-1 text-xs font-medium text-slate-800 hover:bg-slate-100"
                  >
                    {copied ? 'Copied' : 'Copy'}
                  </button>
                </div>
              </div>
            )}
          </div>
        )}
      </section>
    </div>
  )
}

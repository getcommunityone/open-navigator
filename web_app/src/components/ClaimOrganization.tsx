// "Is this your organization?": claim an organization's page, ask for a correction or removal, and (once verified)
// propose a description, website and contact details (#4316). Every submission is stored pending for review;
// nothing is published automatically. A claimed page is not an endorsement.
import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../contexts/AuthContext'
import { useOfferedProviders } from '../hooks/useOfferedProviders'
import PanelSkeleton from './loading/PanelSkeleton'
import { NEUTRAL_LINE } from '../utils/neutralLine'
import { claimErrorMessage } from '../api/personClaims'
import {
  claimOrganization,
  fetchMyOrganizationClaim,
  proposeOrganizationEdit,
  type OrganizationClaim,
  type OrganizationEditField,
} from '../api/organizationClaims'

const PROVIDERS: { id: string; name: string }[] = [
  { id: 'google', name: 'Google' },
  { id: 'facebook', name: 'Facebook' },
  { id: 'github', name: 'GitHub' },
]

const buttonClass =
  'min-h-[44px] rounded-lg border border-slate-300 bg-white px-4 py-2 text-sm font-semibold text-slate-800 shadow-sm hover:bg-slate-100 focus:outline-none focus:ring-2 focus:ring-teal-600 disabled:opacity-50'
const primaryClass =
  'min-h-[44px] rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-teal-800 focus:outline-none focus:ring-2 focus:ring-teal-600 disabled:opacity-50'
const inputClass = 'w-full rounded-md border border-slate-300 px-3 py-2 text-sm text-slate-900 focus:outline-none focus:ring-2 focus:ring-teal-600'

function EditForm({
  claimId,
  field,
  label,
  multiline,
  placeholder,
  inputType = 'text',
}: {
  claimId: number
  field: OrganizationEditField
  label: string
  multiline?: boolean
  placeholder?: string
  inputType?: string
}) {
  const [value, setValue] = useState('')
  const [state, setState] = useState<'idle' | 'sending' | 'sent'>('idle')
  const [error, setError] = useState<string | null>(null)
  const inputId = `org-claim-${field}`

  const submit = async (e: FormEvent) => {
    e.preventDefault()
    if (!value.trim()) return
    setState('sending')
    setError(null)
    try {
      await proposeOrganizationEdit(claimId, field, value.trim())
      setState('sent')
      setValue('')
    } catch (err) {
      setError(claimErrorMessage(err, 'Could not send this. Please try again.'))
      setState('idle')
    }
  }

  const common = {
    id: inputId,
    maxLength: 4000,
    value,
    placeholder,
    className: inputClass,
    onChange: (e: { target: { value: string } }) => {
      setValue(e.target.value)
      if (state === 'sent') setState('idle')
    },
  }
  return (
    <form onSubmit={submit} className="space-y-2">
      <label htmlFor={inputId} className="block text-sm font-medium text-slate-800">
        {label}
      </label>
      {multiline ? <textarea rows={4} {...common} /> : <input type={inputType} {...common} />}
      <div className="flex items-center gap-3">
        <button type="submit" disabled={state === 'sending' || !value.trim()} className={buttonClass}>
          {state === 'sending' ? 'Sending…' : 'Send'}
        </button>
        {state === 'sent' && (
          <span role="status" className="text-sm text-teal-800">
            Sent for review
          </span>
        )}
        {error && (
          <span role="alert" className="text-sm text-red-700">
            {error}
          </span>
        )}
      </div>
    </form>
  )
}

export default function ClaimOrganization({ masterOrgId }: { masterOrgId: string }) {
  const offeredProviders = useOfferedProviders(PROVIDERS, (p) => p.id)
  const { isAuthenticated, isLoading: authLoading, login } = useAuth()
  const [claim, setClaim] = useState<OrganizationClaim | null>(null)
  const [loading, setLoading] = useState(false)
  const [claiming, setClaiming] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!isAuthenticated) {
      setClaim(null)
      return
    }
    let cancelled = false
    setLoading(true)
    fetchMyOrganizationClaim(masterOrgId)
      .then((c) => {
        if (!cancelled) setClaim(c)
      })
      .catch(() => {
        if (!cancelled) setClaim(null)
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })
    return () => {
      cancelled = true
    }
  }, [isAuthenticated, masterOrgId])

  const onClaim = async () => {
    setClaiming(true)
    setError(null)
    try {
      setClaim(await claimOrganization(masterOrgId))
    } catch (err) {
      setError(claimErrorMessage(err, 'Could not claim this page. Please try again.'))
    } finally {
      setClaiming(false)
    }
  }

  return (
    <section className="mt-10 rounded-xl border border-stone-200 bg-white p-6" aria-labelledby="claim-organization-heading">
      <h2 id="claim-organization-heading" className="font-serif text-xl font-semibold text-stone-900">
        Is this your organization?
      </h2>

      {authLoading || loading ? (
        <PanelSkeleton what="your claim status" minHeight={72} lines={2} />
      ) : !isAuthenticated ? (
        <>
          <p className="mt-2 text-sm text-slate-600">
            Sign in to claim this page, ask for a correction or ask for it to be removed. If your sign-in email is on the
            domain of the organization&apos;s own website, you can also add a description, website and contact details.
          </p>
          <div className="mt-3 flex flex-wrap gap-2">
            {offeredProviders.map((p) => (
              <button key={p.id} type="button" onClick={() => login(p.id, window.location.href)} className={buttonClass}>
                Continue with {p.name}
              </button>
            ))}
          </div>
        </>
      ) : !claim ? (
        <>
          <p className="mt-2 text-sm text-slate-600">
            We check your sign-in email against the website we have on file for this organization. We never show your name
            or email on this page.
          </p>
          <button type="button" onClick={onClaim} disabled={claiming} className={`mt-3 ${primaryClass}`}>
            {claiming ? 'Claiming…' : 'Claim this page'}
          </button>
          {error && (
            <p role="alert" className="mt-2 text-sm text-red-700">
              {error}
            </p>
          )}
        </>
      ) : claim.status === 'rejected' ? (
        <p className="mt-2 text-sm text-slate-700">We reviewed this claim and could not confirm it.</p>
      ) : (
        <div className="mt-2 space-y-5">
          {claim.status === 'verified' ? (
            <p role="status" className="text-sm font-medium text-teal-800">
              Verified: your sign-in email is on this organization&apos;s website domain
            </p>
          ) : (
            <p role="status" className="text-sm text-slate-700">
              We&apos;ll review this claim by hand. Meanwhile you can ask for a correction or removal.
            </p>
          )}

          {claim.status === 'verified' && (
            <>
              <p className="text-sm text-slate-600">
                Approved words appear on this page under &ldquo;From the organization&rdquo;, apart from the record. The record
                itself (IRS figures, meeting mentions) can&apos;t be changed here.
              </p>
              <EditForm claimId={claim.organization_claim_id} field="description" label="Description" multiline />
              <EditForm
                claimId={claim.organization_claim_id}
                field="website_url"
                label="Website (https://)"
                inputType="url"
                placeholder="https://"
              />
              <EditForm claimId={claim.organization_claim_id} field="contact" label="Contact details" multiline />
            </>
          )}
          <EditForm
            claimId={claim.organization_claim_id}
            field="correction"
            label="Ask for a correction"
            multiline
            placeholder="What is wrong or missing on this page?"
          />
          <EditForm
            claimId={claim.organization_claim_id}
            field="removal"
            label="Ask for this page to be removed"
            multiline
            placeholder="Why should it be removed?"
          />
        </div>
      )}

      <p className="mt-5 text-xs text-slate-500">
        A claimed page is not an endorsement. {NEUTRAL_LINE}
      </p>
    </section>
  )
}

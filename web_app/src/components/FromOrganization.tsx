// What the organization itself says (#4316): the approved description, website and contact details, shown apart
// from the record. Nothing shows until a person has approved it; a claimed page is not an endorsement.
import { useQuery } from '@tanstack/react-query'
import { fetchFromOrganization } from '../api/organizationClaims'

export default function FromOrganization({ masterOrgId, orgName }: { masterOrgId: string; orgName: string }) {
  const q = useQuery({
    queryKey: ['organization', masterOrgId, 'from-organization'],
    queryFn: () => fetchFromOrganization(masterOrgId),
    retry: false,
  })
  const d = q.data
  if (!d || !(d.description || d.website_url || d.contact)) return null
  return (
    <section className="mt-6 rounded-xl border border-teal-200 bg-teal-50 p-5 text-sm" aria-labelledby="from-org-h">
      <h2 id="from-org-h" className="font-serif text-xl font-semibold text-stone-900">
        From {orgName}
      </h2>
      <p className="mt-1 text-xs text-stone-500">
        Written by the organization and checked before it was added. It is not part of our record, and showing it is not an
        endorsement.
      </p>
      {d.description && <p className="mt-3 whitespace-pre-line text-stone-800">{d.description}</p>}
      <dl className="mt-3 grid gap-x-8 gap-y-2 sm:grid-cols-2">
        {d.website_url && (
          <div>
            <dt className="text-stone-500">Website</dt>
            <dd>
              <a href={d.website_url} target="_blank" rel="noopener noreferrer" className="text-teal-700 underline underline-offset-2">
                {d.website_url.replace(/^https?:\/\//, '').replace(/\/$/, '')}
              </a>
            </dd>
          </div>
        )}
        {d.contact && (
          <div>
            <dt className="text-stone-500">Contact</dt>
            <dd className="whitespace-pre-line text-stone-900">{d.contact}</dd>
          </div>
        )}
      </dl>
    </section>
  )
}

// API client for claiming an organization's page (#4316).
//   POST /api/organizations/claim                                 {master_org_id}
//   GET  /api/organizations/claim?master_org_id=...
//   POST /api/organizations/claim/{organization_claim_id}/edits   {field, new_value}
//   GET  /api/organizations/claim/from-organization?master_org_id=...   (public, no sign-in)
// The first three need a signed-in user. Nothing is published automatically: every edit is stored pending.
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export type OrganizationClaimStatus = 'pending' | 'verified' | 'rejected'
export type OrganizationEditField = 'description' | 'website_url' | 'contact' | 'correction' | 'removal'

export interface OrganizationClaim {
  organization_claim_id: number
  master_org_id: string
  status: OrganizationClaimStatus
  /** 'website_domain' when the sign-in email is on the organization's own website domain. */
  verified_via: string | null
  created_at: string | null
  updated_at: string | null
}

export interface FromOrganization {
  master_org_id: string
  description: string | null
  website_url: string | null
  contact: string | null
}

export async function fetchMyOrganizationClaim(masterOrgId: string): Promise<OrganizationClaim | null> {
  const res = await api.get<OrganizationClaim | null>('/organizations/claim', { params: { master_org_id: masterOrgId } })
  return res.data ?? null
}

export async function claimOrganization(masterOrgId: string): Promise<OrganizationClaim> {
  return withSpan('organization-claim.claim', async (span) => {
    const res = await api.post<OrganizationClaim>('/organizations/claim', { master_org_id: masterOrgId })
    span.setAttribute('organization_claim.status', res.data.status)
    return res.data
  })
}

export async function proposeOrganizationEdit(
  organizationClaimId: number,
  field: OrganizationEditField,
  newValue: string,
): Promise<void> {
  await withSpan(
    'organization-claim.edit',
    async () => {
      await api.post(`/organizations/claim/${organizationClaimId}/edits`, { field, new_value: newValue })
    },
    { 'organization_claim.field': field },
  )
}

export async function fetchFromOrganization(masterOrgId: string): Promise<FromOrganization> {
  const res = await api.get<FromOrganization>('/organizations/claim/from-organization', { params: { master_org_id: masterOrgId } })
  return res.data
}

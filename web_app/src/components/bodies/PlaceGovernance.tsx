import { useQuery } from '@tanstack/react-query'
import api from '../../lib/api'
import { withSpan } from '../../instrumentation'
import { Link } from 'react-router-dom'
import { governedBy, type JurisdictionBodies } from '../../lib/governingBodies'
import { townPath } from '../../utils/townPaths'
import HowCalculated from '../stance/HowCalculated'
import MemberCards from './MemberCards'
import { OfficialsHeard, WhoGoverns } from './WhoGoverns'
import CouncilDistrictFinder from './CouncilDistrictFinder'

/**
 * #2762: a place with no government of its own says, in plain words, which town or county governs it, with a link to
 * that government's page; the Census reason is behind the ⓘ.
 */
export function GoverningNote({ data }: { data: JurisdictionBodies }) {
  const g = governedBy(data)
  if (!g) return null
  return (
    <p className="mb-4 rounded-lg border border-teal-200 bg-teal-50 p-4 text-base text-gray-900" data-testid="governed-by">
      {g.lead}
      <Link to={townPath(g.governingId)} className="font-semibold text-teal-800 underline">
        {g.governingName}
      </Link>
      .{' '}
      <HowCalculated caption={{ method: g.how, basis: null }} />
    </p>
  )
}

/** Loads GET /api/jurisdictions/{id}/bodies for the place page and renders both sections (#1446). */
export default function PlaceGovernance({ jurisdictionId, followGoverning = true }: { jurisdictionId: string; /** Show the governing place's bodies under a community (#2762); off for that nested copy. */ followGoverning?: boolean }) {
  const { data, isLoading, isError } = useQuery<JurisdictionBodies>({
    queryKey: ['jurisdiction-bodies', jurisdictionId],
    queryFn: () =>
      withSpan(
        'jurisdiction_bodies.load',
        async () => (await api.get<JurisdictionBodies>(`/jurisdictions/${encodeURIComponent(jurisdictionId)}/bodies`)).data,
        { 'jurisdiction.id': jurisdictionId },
      ),
    enabled: Boolean(jurisdictionId),
    staleTime: 1000 * 60 * 10,
  })
  if (isLoading) {
    return (
      <p className="mb-8 rounded-lg border border-gray-200 bg-white p-4 text-sm text-gray-600" aria-live="polite">
        Loading who governs this place…
      </p>
    )
  }
  if (isError || !data) {
    return (
      <p className="mb-8 rounded-lg border border-gray-200 bg-white p-4 text-sm text-gray-600">
        Governing bodies are unavailable right now.
      </p>
    )
  }
  const governing = followGoverning ? governedBy(data) : null
  if (governing) {
    // A community has no bodies of its own: show the governing place's bodies and meetings instead (#2762).
    return (
      <>
        <GoverningNote data={data} />
        <PlaceGovernance jurisdictionId={governing.governingId} followGoverning={false} />
      </>
    )
  }
  return (
    <>
      <MemberCards data={data} />
      <CouncilDistrictFinder jurisdictionId={data.jurisdiction_id} />
      <WhoGoverns data={data} />
      <OfficialsHeard data={data} />
    </>
  )
}

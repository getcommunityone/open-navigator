// GET /api/jurisdictions/{id}/bodies: one request, shared by the Government tab (#1446) and the town's front page (#5595).
import { withSpan } from '../instrumentation'
import api from '../lib/api'
import type { JurisdictionBodies } from '../lib/governingBodies'

export const bodiesQuery = (jurisdictionId: string) => ({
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

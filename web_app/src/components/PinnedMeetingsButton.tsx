import { useQuery } from '@tanstack/react-query'
import { Link } from 'react-router-dom'
import api from '../lib/api'
import { GET_WEEKLY_HASH } from './place/townWeekly'

const VALID_GEOID_RE = /^(\d{5}|\d{7})$/

interface MeetingDocumentsCountResponse {
  meeting_count?: number | null
}

/**
 * Normalize a county (5-digit) or place (7-digit) GEOID for the
 * `/api/jurisdiction/{geoid}/meeting-documents` lookup. Returns `null` for
 * missing or non-matching identifiers so no spurious request is made.
 */
export function normalizeMeetingsGeoid(
  raw: string | number | null | undefined,
  digits?: 5 | 7,
): string | null {
  if (raw == null) return null
  const text = String(raw).trim()
  if (!/^\d+$/.test(text)) return null
  const padded = digits ? text.padStart(digits, '0') : text
  return VALID_GEOID_RE.test(padded) ? padded : null
}

/**
 * Fetch the meeting-document count for a validated 5- or 7-digit GEOID.
 * Returns `undefined` when the count is missing or the request fails, so
 * callers hide the button instead of guessing.
 */
export async function fetchJurisdictionMeetingCount(
  geoid: string | null | undefined,
): Promise<number | undefined> {
  const valid = normalizeMeetingsGeoid(geoid)
  if (!valid) return undefined
  try {
    const response = await api.get<MeetingDocumentsCountResponse>(
      `/jurisdiction/${encodeURIComponent(valid)}/meeting-documents`,
    )
    const count = response.data?.meeting_count
    return typeof count === 'number' && Number.isFinite(count) ? count : undefined
  } catch {
    return undefined
  }
}

export function shouldShowMeetingsButton(
  geoid: string | null | undefined,
  meetingCount: number | null | undefined,
): boolean {
  return (
    Boolean(normalizeMeetingsGeoid(geoid)) &&
    typeof meetingCount === 'number' &&
    Number.isFinite(meetingCount) &&
    meetingCount > 0
  )
}

export function PinnedMeetingsButtonView({
  geoid,
  meetingCount,
}: {
  geoid: string | null | undefined
  meetingCount: number | null | undefined
}) {
  const validGeoid = normalizeMeetingsGeoid(geoid)
  if (!validGeoid || !shouldShowMeetingsButton(validGeoid, meetingCount)) {
    return null
  }

  return (
    <>
    <Link
      to={`/jurisdiction/${encodeURIComponent(validGeoid)}/meetings`}
      className="inline-flex items-center justify-center gap-1.5 rounded-md bg-teal-600 px-2.5 py-1.5 text-[11px] font-semibold text-white shadow-sm hover:bg-teal-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-teal-500"
    >
      Open meetings →
    </Link>
    {/* #4252: the map's own action: the place's weekly email. */}
    <Link
      to={`/jurisdiction/${encodeURIComponent(validGeoid)}${GET_WEEKLY_HASH}`}
      className="inline-flex items-center justify-center rounded-md border border-teal-700 bg-white px-2.5 py-1.5 text-[11px] font-semibold text-teal-800 hover:bg-teal-50"
    >
      Get its weekly email
    </Link>
    </>
  )
}

/**
 * Conditional "Open meetings →" button for a pinned county (5-digit GEOID) or
 * place (7-digit GEOID) card on the live Data Explorer map (#1184).
 *
 * Matches the `fillMeetingsSlot` rule in `lib/mapPopup.ts`: only renders when
 * `GET /api/jurisdiction/{geoid}/meeting-documents` reports a finite
 * `meeting_count > 0`. Renders nothing while loading, on 0 documents, on an
 * invalid GEOID, or on a failed lookup.
 */
export function PinnedMeetingsButton({ geoid }: { geoid: string | null | undefined }) {
  const validGeoid = normalizeMeetingsGeoid(geoid)

  const { data: meetingCount } = useQuery<number | undefined>({
    queryKey: ['jurisdiction-meeting-count', validGeoid],
    enabled: Boolean(validGeoid),
    staleTime: 5 * 60 * 1000,
    retry: false,
    queryFn: () => fetchJurisdictionMeetingCount(validGeoid),
  })

  return <PinnedMeetingsButtonView geoid={validGeoid} meetingCount={meetingCount} />
}

export default PinnedMeetingsButton

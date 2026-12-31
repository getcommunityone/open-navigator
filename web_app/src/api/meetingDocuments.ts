// Agendas and minutes (#5714): one meeting's files, and a place's newest ones.
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export type OfficialDocumentType = 'agenda' | 'minutes' | 'packet'

/** One file of GET /api/meeting-documents. */
export interface OfficialDocument {
  document_type: OfficialDocumentType
  document_url: string
  document_title: string | null
  /** ISO yyyy-mm-dd */
  meeting_date: string | null
  match_basis: string
  source_label: string | null
  /** False when the file can only be read where it is published. */
  opens_here: boolean
}

export interface OfficialDocumentsResponse {
  video_id: string
  /** The meeting's own files, agenda first. */
  documents: OfficialDocument[]
  /** Files of the same place and day that we can't tie to this meeting. */
  same_day: OfficialDocument[]
}

/** `videoId` is a YouTube id, or 'openpublica:<meeting id>'. An unknown one answers with empty lists. */
export async function fetchOfficialDocuments(videoId: string): Promise<OfficialDocumentsResponse> {
  return withSpan(
    'meeting_documents.for_meeting',
    async () => {
      const res = await api.get<OfficialDocumentsResponse>('/meeting-documents', { params: { video_id: videoId } })
      return res.data
    },
    { 'meeting.video_id': videoId },
  )
}

/** One meeting of GET /api/jurisdiction/{id}/meeting-documents, with its files. */
export interface PlaceMeetingDocuments {
  doc_date: string | null
  body_name: string | null
  event_meeting_id: string | number | null
  documents: {
    document_type: string
    document_url: string
    source: string | null
    source_label?: string | null
    /** False when the file can only be read where it is published. */
    opens_here?: boolean
  }[]
}

export interface PlaceMeetingDocumentsResponse {
  jurisdiction_id: string
  jurisdiction_name?: string | null
  meeting_count: number
  document_count: number
  meetings: PlaceMeetingDocuments[]
}

/** A place's meetings that have a file, newest first. `limit` asks for only the newest ones; without it, all of them. */
export async function fetchPlaceMeetingDocuments(jurisdictionId: string, limit?: number): Promise<PlaceMeetingDocumentsResponse> {
  return withSpan(
    'meeting_documents.load',
    async () => {
      const res = await api.get<PlaceMeetingDocumentsResponse>(
        `/jurisdiction/${encodeURIComponent(jurisdictionId)}/meeting-documents`,
        limit ? { params: { limit } } : undefined,
      )
      return res.data
    },
    { 'jurisdiction.id': jurisdictionId, ...(limit ? { 'documents.limit': limit } : {}) },
  )
}

/** Admin data-request tracker client (#2579). */
import api from '../lib/api'
import { withSpan } from '../instrumentation'

export type DataRequestStatus =
  | 'drafted'
  | 'sent'
  | 'replied'
  | 'granted'
  | 'declined'
  | 'referred'
  | 'bounced'
  | 'no_contact'
  | 'unknown'

export interface DataRequest {
  number: number
  title: string
  url: string
  organization: string | null
  source: string | null
  source_url: string | null
  send_to: string | null
  draft_url: string | null
  status: DataRequestStatus
  state: 'open' | 'closed'
  updated_at: string
}

export interface DataRequestsResponse {
  requests: DataRequest[]
  fetched_at: string
}

export async function fetchDataRequests(): Promise<DataRequestsResponse> {
  return withSpan('admin.data-requests.load', async () => {
    const res = await api.get<DataRequestsResponse>('/data-requests')
    return res.data
  })
}

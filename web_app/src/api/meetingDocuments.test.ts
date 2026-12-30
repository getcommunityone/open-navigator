// The two agenda and minutes requests (#5714). Names here are test fixtures, not records.
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchOfficialDocuments, fetchPlaceMeetingDocuments } from './meetingDocuments'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

const get = vi.mocked(api.get)

describe('agenda and minutes requests', () => {
  beforeEach(() => get.mockReset().mockResolvedValue({ data: { documents: [] }, status: 200, statusText: 'OK' }))

  it('asks for one meeting by its recording key, as a parameter the client encodes', async () => {
    await expect(fetchOfficialDocuments('openpublica:abc123')).resolves.toEqual({ documents: [] })
    expect(get).toHaveBeenCalledWith('/meeting-documents', { params: { video_id: 'openpublica:abc123' } })
  })

  it('asks a place for its newest meetings with limit, and for all of them without', async () => {
    await fetchPlaceMeetingDocuments('testville_0100001', 6)
    expect(get).toHaveBeenLastCalledWith('/jurisdiction/testville_0100001/meeting-documents', { params: { limit: 6 } })
    await fetchPlaceMeetingDocuments('testville_0100001')
    expect(get).toHaveBeenLastCalledWith('/jurisdiction/testville_0100001/meeting-documents', undefined)
  })
})

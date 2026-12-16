// API client for a place's header photo (GET /api/jurisdiction/{id}/photo, #2327).
// The photo is a freely licensed Wikimedia Commons file with its credit, or null.
import api from '../lib/api'

export interface PlacePhoto {
  place_photo_id: string
  jurisdiction_id: string
  /** Commons thumbnail (1600 px), https. */
  image_url: string
  credit_author: string
  /** Public domain, CC0, CC BY or CC BY-SA, as Commons names it (e.g. "CC BY-SA 4.0"). */
  license: string
  license_url: string | null
  commons_page_url: string
  /** P948 (page banner) or P18 (main image). */
  source_property: string | null
}

export interface PlacePhotoResponse {
  jurisdiction_id: string
  /** False until the place_photo mart is published. */
  available: boolean
  photo: PlacePhoto | null
}

export async function fetchPlacePhoto(jurisdictionId: string): Promise<PlacePhotoResponse> {
  const res = await api.get<PlacePhotoResponse>(`/jurisdiction/${encodeURIComponent(jurisdictionId)}/photo`)
  return res.data
}

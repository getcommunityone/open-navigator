// What the page needs to build an Every.org donate link (#2348): GET /api/donations/config.
import api from '../lib/api'

export interface DonationConfig {
  enabled: boolean
  communityone_slug: string | null
  webhook_token: string | null
}

export async function fetchDonationConfig(): Promise<DonationConfig> {
  const { data } = await api.get<DonationConfig>('/donations/config')
  return data
}

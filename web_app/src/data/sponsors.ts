// #3580: sponsors, grants and in-kind discounts named on /about. Add a sponsor only once the owner confirms it
// (CLAUDE.md "No Fabricated Data"): no made-up names, tiers or amounts.

export type SponsorTier = 'gold' | 'silver' | 'bronze' | 'in_kind'

export const SPONSOR_TIERS: { tier: SponsorTier; label: string }[] = [
  { tier: 'gold', label: 'Gold' },
  { tier: 'silver', label: 'Silver' },
  { tier: 'bronze', label: 'Bronze' },
  { tier: 'in_kind', label: 'In-kind' },
]

export interface Sponsor {
  name: string
  url: string
  tier: SponsorTier
  /** One plain line on what the sponsor gives. */
  gives: string
}

export const SPONSORS: Sponsor[] = [
  {
    name: 'VidNavigator',
    url: 'https://vidnavigator.com',
    tier: 'gold',
    gives: 'Video transcription and extraction credits (enterprise account)',
  },
]

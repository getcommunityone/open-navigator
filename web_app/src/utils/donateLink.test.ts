import { describe, expect, it } from 'vitest'
import { gaClientId } from '../lib/analytics'
import { everyOrgDonateUrl, newPartnerDonationId, partnerMetadata } from './donateLink'

const input = {
  identifier: 'communityone',
  action: 'add_public_hearing',
  topic: 'data-centers',
  stateCode: 'GA',
  recipient: 'communityone' as const,
  webhookToken: 'tok',
  gaClientId: '123.456',
  partnerDonationId: '11111111-2222-4333-a444-555555555555',
}

describe('everyOrgDonateUrl (#2348)', () => {
  it('builds the documented donate link with the partner fields', () => {
    const u = new URL(everyOrgDonateUrl(input)!)
    expect(u.origin + u.pathname).toBe('https://www.every.org/communityone')
    expect(u.hash).toBe('#donate')
    expect(u.searchParams.get('partner_donation_id')).toBe(input.partnerDonationId)
    expect(u.searchParams.get('webhook_token')).toBe('tok')
    expect(JSON.parse(atob(u.searchParams.get('partner_metadata')!))).toEqual({
      action: 'add_public_hearing', topic: 'data-centers', state_code: 'GA', recipient: 'communityone', ga_client_id: '123.456',
    })
  })
  it('accepts an EIN and refuses anything that is not a slug or EIN', () => {
    expect(everyOrgDonateUrl({ ...input, identifier: '271661997' })).toMatch(/^https:\/\/www\.every\.org\/271661997\?/)
    expect(everyOrgDonateUrl({ ...input, identifier: '../evil' })).toBeNull()
    expect(everyOrgDonateUrl({ ...input, identifier: '' })).toBeNull()
  })
  it('leaves out the webhook token when none is configured', () => {
    expect(new URL(everyOrgDonateUrl({ ...input, webhookToken: null })!).searchParams.has('webhook_token')).toBe(false)
  })
  it('metadata carries codes only', () => {
    expect(Object.keys(JSON.parse(atob(partnerMetadata(input))))).toEqual(['action', 'topic', 'state_code', 'recipient', 'ga_client_id'])
  })
  it('makes a fresh uuid per click', () => {
    const a = newPartnerDonationId()
    expect(a).toMatch(/^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/)
    expect(newPartnerDonationId()).not.toBe(a)
  })
})

describe('gaClientId', () => {
  it('reads the client id from the _ga cookie', () => {
    expect(gaClientId('foo=1; _ga=GA1.1.123456.789012; bar=2')).toBe('123456.789012')
    expect(gaClientId('_ga=GA1.2.5.6')).toBe('5.6')
    expect(gaClientId('foo=1')).toBeNull()
    expect(gaClientId('_ga_ABC=GS1.1.x')).toBeNull()
  })
})

import { describe, expect, it } from 'vitest'
import { helpCallScript, helpText, helpVoiceScript, type HelpForScript } from './helpScripts'

const safe: HelpForScript = { name: 'Safe Place', phone: '205-555-0100', city: 'Tuscaloosa', state_code: 'AL', address: '1 Hidden Rd', location_withheld: true, website_url: null }
const clinic: HelpForScript = { name: 'Mercy Clinic', phone: null, city: 'Mobile', state_code: 'AL', address: '5 Bay St', location_withheld: false, website_url: 'https://mercy.example.org' }

describe('help listing scripts (#2367)', () => {
  it('the text gives the name, phone and city, and never an address the record withholds', () => {
    const t = helpText(safe)
    expect(t).toContain('Safe Place')
    expect(t).toContain('205-555-0100')
    expect(t).toContain('Tuscaloosa, AL')
    expect(t).not.toContain('Hidden')
  })

  it('an address the record shows is in the text, with the website', () => {
    const t = helpText(clinic)
    expect(t).toContain('5 Bay St, Mobile, AL')
    expect(t).toContain('https://mercy.example.org')
    expect(t).toMatch(/call first/i)
  })

  it('the voice script says it aloud: no link, no withheld address', () => {
    const v = helpVoiceScript(safe)
    expect(v).toContain('205-555-0100')
    expect(v).not.toContain('Hidden')
    expect(helpVoiceScript(clinic)).not.toContain('https://')
  })

  it('the call script asks what to confirm: room and what to bring for a shelter, new patients and cost for a health center', () => {
    expect(helpCallScript(safe, 'shelter')).toMatch(/room tonight/)
    const h = helpCallScript(clinic, 'health_care')
    expect(h).toContain('Mercy Clinic')
    expect(h).toMatch(/new patients/)
    expect(h).toMatch(/book a visit/)
    expect(h).toMatch(/sliding fee/)
  })
})

describe('help listing conversions (#2367)', () => {
  it('a call under Health care is call_health_center; any other tag is contact_shelter', async () => {
    const { helpEvents } = await import('./helpScripts')
    expect(helpEvents('health_care')).toMatchObject({ call: 'call_health_center', share: 'share_health_center' })
    expect(helpEvents('shelter')).toMatchObject({ call: 'contact_shelter', share: 'share_shelter' })
    expect(helpEvents('food_pantry').call).toBe('contact_shelter')
  })
})

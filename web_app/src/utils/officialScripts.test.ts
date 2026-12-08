import { describe, expect, it } from 'vitest'
import { officialActionEvents } from './officialActionEvents'
import { callScript, emailDraft, mailtoHref, officialLabel, officialShareText, officialVoiceScript, servedPlace, telHref, type OfficialForScript } from './officialScripts'

const mayor: OfficialForScript = { name: 'Pat Example', office: 'Mayor', district: null, phone: '(205) 555-0100', email: 'mayor@example.gov', contact_url: null, jurisdiction: 'Tuscaloosa Government' }
const member: OfficialForScript = { name: 'Lee Sample', office: 'Council Member', district: '3', phone: null, email: null, contact_url: 'https://example.gov', jurisdiction: null }

describe('officialLabel / servedPlace', () => {
  it('puts the office first and the district after', () => {
    expect(officialLabel(mayor)).toBe('Mayor Pat Example')
    expect(officialLabel(member)).toBe('Council Member Lee Sample (District 3)')
    expect(officialLabel({ ...member, office: 'Council Member, District 3' })).toBe('Council Member, District 3 Lee Sample')
  })
  it('drops the source suffix, or uses the scope', () => {
    expect(servedPlace(mayor, 'X')).toBe('Tuscaloosa')
    expect(servedPlace(member, 'Northport')).toBe('Northport')
  })
})

describe('telHref / mailtoHref', () => {
  it('keeps digits only and rejects what is not a number', () => {
    expect(telHref('(205) 555-0100')).toBe('tel:2055550100')
    expect(telHref('+1 205.555.0100 ext. 12')).toBe('tel:+12055550100')
    expect(telHref('call city hall')).toBeNull()
    expect(telHref(null)).toBeNull()
  })
  it('only links a real address', () => {
    expect(mailtoHref('mayor@example.gov', { subject: 'a b', body: 'c' })).toBe('mailto:mayor@example.gov?subject=a%20b&body=c')
    expect(mailtoHref('not an email', { subject: '', body: '' })).toBeNull()
  })
})

describe('scripts', () => {
  it('the call script names the official, the place and the topic, with brackets for the reader', () => {
    const s = callScript(mayor, 'data centers', 'Tuscaloosa')
    expect(s).toContain('I live in Tuscaloosa.')
    expect(s).toContain("I'm calling Mayor Pat Example about data centers.")
    expect(s).toContain('where the mayor stands')
    expect(s).toContain('[your name]')
  })
  it('the email has a subject and a body to fill in', () => {
    const d = emailDraft(member, 'data centers', 'Northport')
    expect(d.subject).toBe('Data centers in Northport')
    expect(d.body.startsWith('Dear Council Member Lee Sample (District 3),')).toBe(true)
  })
  it('the message for someone else carries only the contacts on record', () => {
    expect(officialShareText(mayor, 'data centers', 'T')).toBe(
      'If you want to speak up about data centers in Tuscaloosa, you can contact Mayor Pat Example:\nCall (205) 555-0100\nEmail mayor@example.gov',
    )
    expect(officialShareText(member, 'x', 'Northport')).toContain('https://example.gov')
    expect(officialVoiceScript(member, 'x', 'Northport')).toContain('I can send you how to reach them')
  })
})

describe('officialActionEvents (#2360)', () => {
  const ev = officialActionEvents('data-centers', 'AL')
  it('fires the representative key events', () => {
    expect(ev.call).toEqual([['call_representative', { topic: 'data-centers', state_code: 'AL', level: 'local' }]])
    expect(ev.email).toEqual([['email_representative', { topic: 'data-centers', state_code: 'AL', level: 'local' }]])
    expect(ev.open).toEqual([['select_content', { topic: 'data-centers', state_code: 'AL', content_type: 'action_open', item_id: 'representative' }]])
    expect(ev.share('text')).toEqual([
      ['share_representative', { topic: 'data-centers', state_code: 'AL', level: 'local', method: 'text', for_someone_else: true }],
      ['send_text', { topic: 'data-centers', state_code: 'AL', content_type: 'representative' }],
    ])
    expect(ev.share('copy')).toHaveLength(1)
  })
})

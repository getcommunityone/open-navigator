// #4059: ask the city for a number it hasn't published.
import { describe, expect, it } from 'vitest'
import { renderToStaticMarkup } from 'react-dom/server'
import type { CityQuestionOut } from '../../api/cityQuestions'
import { AskCityPanel } from './AskCity'

const data = (o: Partial<CityQuestionOut> = {}): CityQuestionOut => ({
  available: true, jurisdiction_id: 'testville_0100001', jurisdiction_name: 'Testville', last_asked_on: null, has_pending_reply: false,
  question: { key: 'license_count', subject: 'Short-term rental licenses in Testville', body: 'Hello,\n\nHow many?', script: 'Hello, how many?' },
  contact: { email: 'str@testville.gov', phone: null, source_url: 'https://testville.gov/str', website_url: 'https://testville.gov' }, ...o,
})
const html = (d: CityQuestionOut, startOpen = true) => renderToStaticMarkup(<AskCityPanel data={d} topic="short-term-rentals" stateCode="AL" startOpen={startOpen} />)

describe('AskCity (#4059)', () => {
  it('starts closed, as one button', () => {
    expect(html(data(), false)).toContain('Ask Testville')
    expect(html(data(), false)).not.toContain('How many?')
  })

  it('opens a draft to the published office in the reader’s own email', () => {
    const h = html(data())
    expect(h).toContain('mailto:str@testville.gov?subject=Short-term%20rental%20licenses%20in%20Testville')
    expect(h).toContain('I got a reply')
  })

  it('with no email, offers the phone, the website and the question to copy, and never an address', () => {
    const h = html(data({ contact: { email: null, phone: '(205) 555-0100', source_url: null, website_url: 'https://testville.gov' } }))
    expect(h).not.toContain('mailto:')
    expect(h).toContain('Call instead')
    expect(h).toContain('https://testville.gov')
    expect(h).toContain('Copy the question')
  })

  it('says when it was asked lately', () => {
    expect(html(data({ last_asked_on: '2026-12-16' }))).toContain('Dec 16, 2026')
    expect(html(data())).not.toContain('data-asked')
  })

  it('renders nothing with nothing to ask', () => {
    expect(html(data({ question: null }))).toBe('')
  })
})

import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { CareLinksView } from './CareLinks'
import { GetHelpView } from './GetHelpHere'
import { EMERGENCY_NOTICE, careHref, fetchCareLinks, type CareLinksResponse } from '../../api/careLinks'

const get = vi.hoisted(() => vi.fn())
vi.mock('../../lib/api', () => ({ default: { get } }))

const base: CareLinksResponse = {
  available: true,
  emergency_notice: EMERGENCY_NOTICE,
  not_medical_advice: "This isn't medical advice. Wait times change quickly; the facility's own page or phone is the source.",
  facilities: [],
  note: null,
}
const view = (p: Partial<Parameters<typeof CareLinksView>[0]> = {}) =>
  renderToStaticMarkup(<CareLinksView placeName="Tuscaloosa" data={base} loading={false} failed={false} {...p} />)
const noticeFirst = (html: string) => {
  const i = html.indexOf('call 911')
  expect(i).toBeGreaterThan(-1)
  for (const marker of ['data-care-facility', 'data-care-empty', 'data-care-unavailable', 'role="alert"', 'role="status"']) {
    const j = html.indexOf(marker)
    if (j >= 0) expect(i).toBeLessThan(j)
  }
}

describe('Care links on the place page (#2897)', () => {
  it('lists each facility with its links in the API order, each with its checked date, notice first', () => {
    const html = view({
      data: {
        ...base,
        facilities: [
          {
            facility_name: 'Test Medical Center',
            ccn: '010092',
            fallback: null,
            links: [
              { link_kind: 'er_wait', label: 'Posted emergency room wait', url_or_phone: 'https://er.example.org/wait', publisher: 'facility', checked_on: '2026-12-01' },
              { link_kind: 'phone', label: "Call to ask if they're running behind", url_or_phone: '(205) 555-0100', publisher: 'facility', checked_on: '2026-12-01' },
            ],
          },
        ],
      },
    })
    noticeFirst(html)
    expect(html).toContain("isn&#x27;t medical advice")
    expect(html).toContain('Check a wait or book a visit · Tuscaloosa')
    expect(html).toContain('href="https://er.example.org/wait"')
    expect(html).toContain('href="tel:2055550100"')
    expect(html.indexOf('data-care-link="er_wait"')).toBeLessThan(html.indexOf('data-care-link="phone"'))
    expect(html.match(/data-care-checked/g)).toHaveLength(2)
    expect(html).toContain('Dec 1, 2026')
  })

  it('shows the phone fallback for a facility with no web link', () => {
    const html = view({
      data: {
        ...base,
        facilities: [
          {
            facility_name: 'Corner Clinic',
            ccn: null,
            fallback: 'Corner Clinic posts no wait or booking page we could check. Call (205) 555-0101 and ask if they\'re running behind.',
            links: [{ link_kind: 'phone', label: "Call to ask if they're running behind", url_or_phone: '(205) 555-0101', publisher: 'facility', checked_on: '2026-12-01' }],
          },
        ],
      },
    })
    expect(html).toContain('data-care-fallback')
    expect(html).toContain('href="tel:2055550101"')
  })

  it('keeps the 911 notice while loading, on failure, when unpublished and when empty, and invents no link', () => {
    for (const html of [
      view({ data: undefined, loading: true }),
      view({ data: undefined, failed: true }),
      view({ data: { ...base, available: false } }),
      view(),
    ]) {
      noticeFirst(html)
      expect(html).not.toContain('href=')
    }
    expect(view({ data: { ...base, available: false } })).toContain('data-care-unavailable')
    expect(view()).toContain('data-care-empty')
  })

  it('never links a non-http page or a phone with no digits', () => {
    expect(careHref({ link_kind: 'er_wait', url_or_phone: 'javascript:alert(1)' })).toBeNull()
    expect(careHref({ link_kind: 'find_care_schedule', url_or_phone: 'https://x.example.org' })).toBe('https://x.example.org')
    expect(careHref({ link_kind: 'phone', url_or_phone: 'call us' })).toBeNull()
    expect(careHref({ link_kind: 'phone', url_or_phone: '+1 205-555-0100' })).toBe('tel:+12055550100')
  })

  it('asks the API for the place only', async () => {
    get.mockResolvedValueOnce({ data: base })
    await fetchCareLinks('tuscaloosa_0177256')
    expect(get).toHaveBeenCalledWith('/help/care-links', { params: { jurisdiction_id: 'tuscaloosa_0177256' } })
  })

  it('renders the care block inside the help section, above the listings', () => {
    const html = renderToStaticMarkup(
      <GetHelpView placeName="Tuscaloosa" tag="health_care" onTag={() => {}} data={{ available: true, total: 0, items: [], note: null }} loading={false} failed={false}>
        <CareLinksView placeName="Tuscaloosa" data={base} loading={false} failed={false} />
      </GetHelpView>,
    )
    expect(html.indexOf('data-care-links')).toBeGreaterThan(-1)
    expect(html.indexOf('data-care-links')).toBeLessThan(html.indexOf('data-help-empty'))
  })
})

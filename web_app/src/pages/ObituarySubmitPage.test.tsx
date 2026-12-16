import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it, vi } from 'vitest'
import { ObituaryFormView } from './ObituarySubmitPage'
import {
  EMPTY_FORM,
  RIGHTS_TEXT,
  buildObituaryPayload,
  submitErrorMessage,
  submitObituary,
  type ObituaryForm,
} from '../api/obituarySubmit'

const post = vi.hoisted(() => vi.fn())
vi.mock('../lib/api', () => ({ default: { post } }))

const filled = (o: Partial<ObituaryForm> = {}): ObituaryForm => ({
  ...EMPTY_FORM,
  full_name: '  Test   Person ',
  death_date: '2026-12-01',
  obituary_text: ' A notice. ',
  submitter_email: ' Family@Example.org ',
  rights_confirmed: true,
  ...o,
})
const render = (p: Partial<Parameters<typeof ObituaryFormView>[0]> = {}) =>
  renderToStaticMarkup(
    <ObituaryFormView form={EMPTY_FORM} errors={{}} status={{ kind: 'idle' }} onChange={() => {}} onSubmit={() => {}} {...p} />,
  )

describe('Obituary submission form (#3243)', () => {
  it('shows the rights checkbox, the privacy note, both licences (CC BY 4.0 by default) and a hidden honeypot', () => {
    const html = render()
    expect(html).toContain(RIGHTS_TEXT)
    expect(html).toContain('name="rights_confirmed"')
    expect(html).toContain('shorten the names of living people')
    expect(html).toContain('children&#x27;s and grandchildren&#x27;s names')
    expect(html).toContain('health details')
    expect(html).toContain('can&#x27;t be recalled')
    expect(html).toContain(`name="license_type" checked="" value="CC-BY-4.0"`)
    expect(html).toContain('value="CC0"')
    expect(html).toMatch(/aria-hidden="true"[^>]*>.*name="website"/s)
    expect(html).toContain('name="submitter_email"')
    for (const n of ['full_name', 'birth_date', 'death_date', 'city', 'state_code', 'obituary_text', 'service_date', 'service_location_name']) {
      expect(html).toContain(`name="${n}"`)
    }
  })

  it('refuses to send without the rights box ticked, and names each missing field', () => {
    const r = buildObituaryPayload(EMPTY_FORM, '2026-12-16')
    expect(r.ok).toBe(false)
    if (r.ok) return
    expect(Object.keys(r.errors).sort()).toEqual(['death_date', 'full_name', 'obituary_text', 'rights_confirmed', 'submitter_email'])
    const r2 = buildObituaryPayload(filled({ rights_confirmed: false }), '2026-12-16')
    expect(r2.ok).toBe(false)
  })

  it('catches dates the API would refuse', () => {
    const future = buildObituaryPayload(filled({ death_date: '2027-01-01' }), '2026-12-16')
    expect(!future.ok && future.errors.death_date).toBeTruthy()
    const order = buildObituaryPayload(filled({ birth_date: '2026-12-02' }), '2026-12-16')
    expect(!order.ok && order.errors.birth_date).toBeTruthy()
    const live = buildObituaryPayload(filled({ service_livestream_url: 'http://x.example.org' }), '2026-12-16')
    expect(!live.ok && live.errors.service_livestream_url).toBeTruthy()
  })

  it('builds the API body: trimmed, rights_confirmed true, email lower-cased, no service details when none given', () => {
    const r = buildObituaryPayload(filled({ state_code: 'AL' }), '2026-12-16')
    expect(r.ok).toBe(true)
    if (!r.ok) return
    expect(r.payload).toEqual({
      full_name: 'Test Person',
      birth_date: null,
      death_date: '2026-12-01',
      city: null,
      state_code: 'AL',
      obituary_text: 'A notice.',
      service_details: null,
      license_type: 'CC-BY-4.0',
      rights_confirmed: true,
      submitter_email: 'family@example.org',
      website: null,
    })
    const s = buildObituaryPayload(filled({ service_location_name: 'Chapel', service_time: '2 pm' }), '2026-12-16')
    expect(s.ok && s.payload.service_details).toEqual({ date: null, time: '2 pm', location_name: 'Chapel', address: null, livestream_url: null })
  })

  it('posts to the submit route and says it waits for review once sent', async () => {
    post.mockResolvedValueOnce({ data: { id: 'x', status: 'pending_review' } })
    const r = buildObituaryPayload(filled(), '2026-12-16')
    if (!r.ok) throw new Error('form should be valid')
    await expect(submitObituary(r.payload)).resolves.toEqual({ id: 'x', status: 'pending_review' })
    expect(post).toHaveBeenCalledWith('/obituaries/submit', r.payload)
    expect(render({ status: { kind: 'sent' } })).toContain('waiting for review')
  })

  it('gives plain messages for a rate limit, a refused form and an outage', () => {
    expect(submitErrorMessage(429)).toMatch(/wait a minute/)
    expect(submitErrorMessage(422)).toMatch(/could not be accepted/)
    expect(submitErrorMessage(undefined)).toMatch(/try again in a few minutes/)
    expect(render({ status: { kind: 'error', message: submitErrorMessage(429) } })).toContain('data-obit-error')
  })
})

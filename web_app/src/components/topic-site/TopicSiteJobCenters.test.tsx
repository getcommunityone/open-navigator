import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import type { JobsNearPlace } from '../../api/jobResources'
import { JobCentersView } from './TopicSiteJobCenters'

const center = { resource_id: '1', name: 'Sample Career Center', resource_type: 'american_job_center', address: '1 Sample St, Testville, AL', city: 'Testville', state_code: 'AL', phone: '(205) 555-0100', website_url: 'https://example.org', distance_miles: 3.2, source: 'Sample source', source_url: 'https://example.gov', source_updated_at: '2026-10-01' }
const near = (o: Partial<JobsNearPlace> = {}): JobsNearPlace => ({ available: true, total: 1, jobs: [center], ...o })
const view = (d: JobsNearPlace) => renderToStaticMarkup(<JobCentersView d={d} placeName="Testville" />)

describe('job centers near a town', () => {
  it('give the phone, the distance, the source and its date', () => {
    const html = view(near())
    expect(html).toContain('href="tel:2055550100"')
    expect(html).toContain('about 3')
    expect(html).toContain('updated Oct 1, 2026')
  })
  it('leave out an unsafe website', () => {
    expect(view(near({ jobs: [{ ...center, website_url: 'javascript:alert(1)' }] }))).not.toContain('javascript:')
  })
  it('say so when there are none, or none published', () => {
    expect(view(near({ jobs: [], total: 0 }))).toContain('We have no job center on record near Testville.')
    expect(view(near({ available: false, jobs: [], total: 0 }))).toContain('No data available on job centers yet.')
  })
})

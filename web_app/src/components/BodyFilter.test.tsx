import { renderToStaticMarkup } from 'react-dom/server'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import { fetchMeetingBodies } from '../api/meetings'
import { BodyFilterView } from './BodyFilter'
import { meetingsScopeLabel, sanitizeBody } from '../lib/bodyFilter'

vi.mock('../lib/api', () => ({ default: { get: vi.fn() } }))

// #2823: the "Body" dropdown depends on the place. The bodies below are test stand-ins.
const bodies = [
  { body_type: 'council', body_type_label: 'City council', meetings: 40 },
  { body_type: 'planning_zoning', body_type_label: 'Planning and zoning', meetings: 12 },
]
const html = (over: Partial<Parameters<typeof BodyFilterView>[0]> = {}) =>
  renderToStaticMarkup(
    <BodyFilterView state="AL" city="Tuscaloosa" bodies={bodies} value="" onChange={() => {}} {...over} />,
  )

describe('BodyFilterView', () => {
  it('lists the place bodies by name, without counts, and an All bodies option', () => {
    // The bodies list counts every recorded meeting; search lists fewer, so a count here would promise
    // results the list doesn't show (#2823). The results line gives the real count once a body is chosen.
    const h = html()
    expect(h).toContain('Body')
    expect(h).toContain('All bodies')
    expect(h).toContain('>City council</option>')
    expect(h).toContain('>Planning and zoning</option>')
    expect(h).not.toContain('(40)')
  })
  it('selects the chosen body', () => {
    expect(html({ value: 'planning_zoning' })).toMatch(/<option value="planning_zoning"[^>]*selected/)
  })
  it('is hidden without a city, without a state, or when the place has no bodies', () => {
    expect(html({ city: '' })).toBe('')
    expect(html({ state: '' })).toBe('')
    expect(html({ bodies: [] })).toBe('')
    expect(html({ bodies: undefined })).toBe('')
  })
})

describe('sanitizeBody', () => {
  it('keeps a body in the place list, drops one that is not', () => {
    expect(sanitizeBody('council', 'Tuscaloosa', bodies)).toBe('council')
    expect(sanitizeBody('school_board', 'Tuscaloosa', bodies)).toBe('')
  })
  it('drops the body without a city (a city change resets it) and keeps it while the list loads', () => {
    expect(sanitizeBody('council', '', bodies)).toBe('')
    expect(sanitizeBody('council', 'Tuscaloosa', undefined)).toBe('council')
  })
})

describe('meetingsScopeLabel', () => {
  it('names the body when one is chosen', () => {
    expect(meetingsScopeLabel('Meetings', 'Planning and zoning')).toBe('Planning and zoning meetings')
    expect(meetingsScopeLabel('Meetings', '')).toBe('Meetings')
  })
})

describe('fetchMeetingBodies', () => {
  beforeEach(() => vi.mocked(api.get).mockReset())
  it('sends state and city and returns the place bodies', async () => {
    vi.mocked(api.get).mockResolvedValue({ data: { bodies, meetings_with_body: 52, meetings_total: 60 } } as never)
    const r = await fetchMeetingBodies('AL', 'Tuscaloosa')
    expect(api.get).toHaveBeenCalledWith('/meetings/bodies', { params: { state: 'AL', city: 'Tuscaloosa' } })
    expect(r.bodies).toHaveLength(2)
  })
})

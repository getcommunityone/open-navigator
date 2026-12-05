import { renderToStaticMarkup } from 'react-dom/server'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import api from '../lib/api'
import {
  PinnedMeetingsButtonView,
  fetchJurisdictionMeetingCount,
  normalizeMeetingsGeoid,
  shouldShowMeetingsButton,
} from './PinnedMeetingsButton'

vi.mock('../lib/api', () => ({
  default: {
    get: vi.fn(),
  },
}))

const mockedGet = vi.mocked(api.get)

const renderView = (geoid: string | null | undefined, meetingCount: number | null | undefined) =>
  renderToStaticMarkup(
    <MemoryRouter>
      <PinnedMeetingsButtonView geoid={geoid} meetingCount={meetingCount} />
    </MemoryRouter>,
  )

describe('PinnedMeetingsButton (#1184)', () => {
  beforeEach(() => {
    mockedGet.mockReset()
  })

  it('normalizes 5-digit county and 7-digit place geoids and rejects invalid ids', () => {
    expect(normalizeMeetingsGeoid('1033', 5)).toBe('01033')
    expect(normalizeMeetingsGeoid('01033')).toBe('01033')
    expect(normalizeMeetingsGeoid('0177256')).toBe('0177256')
    expect(normalizeMeetingsGeoid('177256', 7)).toBe('0177256')
    expect(normalizeMeetingsGeoid(null)).toBeNull()
    expect(normalizeMeetingsGeoid('')).toBeNull()
    expect(normalizeMeetingsGeoid('0123')).toBeNull()
    expect(normalizeMeetingsGeoid('abcde')).toBeNull()
  })

  it('shows Open meetings button for a 5-digit county with meeting_count > 0 (Colbert 01033)', () => {
    expect(shouldShowMeetingsButton('01033', 72)).toBe(true)
    const html = renderView('01033', 72)
    expect(html).toContain('Open meetings →')
    expect(html).toContain('href="/jurisdiction/01033/meetings"')
  })

  it('shows Open meetings button for a 7-digit place with meeting_count > 0', () => {
    expect(shouldShowMeetingsButton('0177256', 14)).toBe(true)
    const html = renderView('0177256', 14)
    expect(html).toContain('Open meetings →')
    expect(html).toContain('href="/jurisdiction/0177256/meetings"')
  })

  it('renders nothing when meeting_count is 0, missing, or non-finite (e.g. Tuscaloosa 01125)', () => {
    expect(shouldShowMeetingsButton('01125', 0)).toBe(false)
    expect(renderView('01125', 0)).toBe('')
    expect(renderView('01125', undefined)).toBe('')
    expect(renderView('01125', null)).toBe('')
    expect(renderView('01125', Number.NaN)).toBe('')
    expect(renderView('0123', 10)).toBe('')
  })

  it('fetches meeting_count from /jurisdiction/{geoid}/meeting-documents and returns undefined on failure', async () => {
    mockedGet.mockResolvedValueOnce({ data: { meeting_count: 72 } } as never)
    expect(await fetchJurisdictionMeetingCount('01033')).toBe(72)
    expect(mockedGet).toHaveBeenCalledWith('/jurisdiction/01033/meeting-documents')

    mockedGet.mockResolvedValueOnce({ data: { meeting_count: 0 } } as never)
    expect(await fetchJurisdictionMeetingCount('01125')).toBe(0)

    mockedGet.mockRejectedValueOnce(new Error('network down'))
    expect(await fetchJurisdictionMeetingCount('09110')).toBeUndefined()

    mockedGet.mockReset()
    expect(await fetchJurisdictionMeetingCount('bad')).toBeUndefined()
    expect(mockedGet).not.toHaveBeenCalled()
  })
})

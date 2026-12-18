import { renderToStaticMarkup } from 'react-dom/server'
import { describe, expect, it } from 'vitest'
import { DiscoverPaceDetails } from './DiscoverPaceDetails'
import { discoverPaceLabel, fmtEtaLong } from './discoverPaceLogic'

// Local warehouse, 2026-12-18 10:58 CST: 84,415 not searched, 216 searched in the last 24 hours, searches used up.
const quotaOut = {
  not_searched: 84415,
  rate_per_hour: 9.0,
  eta_hours: 9379.4,
  eta_basis: 'last_24h',
  eta_note:
    "At the last 24 hours' rate (216 places). Today's YouTube searches are used up; searches resume after midnight Pacific.",
}

describe('Discover row ETA (#4593)', () => {
  it('renders the ETA, the places left, the reason and the per-place pace', () => {
    const html = renderToStaticMarkup(
      <DiscoverPaceDetails
        row={quotaOut}
        step={{ seconds_per_place: 131.3, last_place: 'Congress Elementary District (4479), AZ', last_place_at: '2026-12-18T16:15:39+00:00' }}
        ago={() => '3m ago'}
      />,
    )
    expect(html).toContain('ETA <b class="text-slate-800">over a year</b> for 84,415 not searched yet')
    expect(html).toContain('searches resume after midnight Pacific')
    expect(html).toContain('2m 11s</b>/place · 216 searched a day')
    expect(html).toContain('Congress Elementary District (4479), AZ')
    expect(html).toContain('3m ago')
  })

  it('shows "—" and the reason when there is no pace', () => {
    const html = renderToStaticMarkup(
      <DiscoverPaceDetails
        row={{ not_searched: 100, rate_per_hour: 0, eta_hours: null, eta_basis: '', eta_note: 'No place searched in the last 24 hours, so no ETA.' }}
        ago={() => null}
      />,
    )
    expect(html).toContain('ETA <b class="text-slate-800">—</b> for 100 not searched yet')
    expect(html).toContain('No place searched in the last 24 hours')
    expect(html).toContain('last place: <b class="text-slate-800">—</b>')
    expect(html).not.toContain('searched a day')
  })

  it('words the row pace', () => {
    expect(discoverPaceLabel(quotaOut)).toBe('216 searched a day · done in over a year')
    expect(discoverPaceLabel({ not_searched: 480, rate_per_hour: 10, eta_hours: 48, eta_basis: 'last_24h' })).toBe(
      '240 searched a day · done in 2 days',
    )
    expect(discoverPaceLabel({ not_searched: 5, rate_per_hour: 0, eta_hours: null, eta_basis: '' })).toBe('no ETA')
    expect(discoverPaceLabel({ not_searched: 0, eta_hours: 0, eta_basis: 'done' })).toBeNull()
  })

  it('says long ETAs plainly', () => {
    expect(fmtEtaLong(null)).toBe('—')
    expect(fmtEtaLong(5)).toBe('5h')
    expect(fmtEtaLong(24 * 3)).toBe('3 days')
    expect(fmtEtaLong(24 * 40)).toBe('40 days')
    expect(fmtEtaLong(24 * 400)).toBe('over a year')
  })
})

describe('latestIso (#4593)', () => {
  it('picks the later time across zones, skipping blanks', async () => {
    const { latestIso } = await import('./discoverPaceLogic')
    expect(latestIso('2026-12-18T15:52:16+00:00', '2026-12-18T10:17:24-06:00')).toBe('2026-12-18T10:17:24-06:00')
    expect(latestIso('', undefined, null)).toBe('')
    expect(latestIso('', '2026-12-18T15:52:16+00:00')).toBe('2026-12-18T15:52:16+00:00')
  })
})

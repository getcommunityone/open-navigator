import { renderToStaticMarkup } from 'react-dom/server'
import { afterEach, describe, expect, it } from 'vitest'
import { badgeDateParts } from '../utils/badgeDate'
import DateBadge from './DateBadge'

const zone = process.env.TZ
afterEach(() => {
  process.env.TZ = zone
})

describe('DateBadge (#5402)', () => {
  it('keeps a date-only value on its own day in every time zone', () => {
    for (const tz of ['Pacific/Kiritimati', 'Pacific/Pago_Pago', 'America/Chicago', 'UTC']) {
      process.env.TZ = tz
      expect(badgeDateParts('2026-12-16')).toEqual({
        iso: '2026-12-16',
        month: 'Dec',
        day: '16',
        weekday: 'Wed',
        full: 'Wednesday, December 16, 2026',
      })
    }
  })

  it('shows month, day and weekday, and says the full date', () => {
    const html = renderToStaticMarkup(<DateBadge date="2026-12-23" />)
    expect(html).toContain('dateTime="2026-12-23"')
    expect(html).toContain('Wednesday, December 23, 2026')
    for (const part of ['>Dec<', '>23<', '>Wed<']) expect(html).toContain(part)
  })

  it('draws nothing without a real date', () => {
    for (const bad of [null, undefined, '', 'TBD', '2026-02-30', '2026-13-01']) {
      expect(renderToStaticMarkup(<DateBadge date={bad} />)).toBe('')
    }
  })
})

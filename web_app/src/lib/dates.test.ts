import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { formatDateOnly, parseDateOnly } from './dates'

describe('formatDateOnly (#4422)', () => {
  it('keeps the calendar day of a date-only value', () => {
    const d = parseDateOnly('2026-05-18')!
    expect([d.getFullYear(), d.getMonth(), d.getDate()]).toEqual([2026, 4, 18])
    expect(formatDateOnly('2026-05-18', { timeZone: undefined, year: 'numeric', month: 'numeric', day: 'numeric' })).toBe(
      new Date(2026, 4, 18).toLocaleDateString(undefined, { year: 'numeric', month: 'numeric', day: 'numeric' }),
    )
  })

  it('reads the date part of an ISO date-time', () => {
    expect(parseDateOnly('2026-05-18T00:00:00Z')!.getDate()).toBe(18)
  })

  it('gives null for a missing or non-date value', () => {
    expect(formatDateOnly(null)).toBeNull()
    expect(formatDateOnly('')).toBeNull()
    expect(formatDateOnly('soon')).toBeNull()
    expect(formatDateOnly('May 18, 2026', { timeZone: 'America/Chicago' })).toBe('5/18/2026')
  })

  it('shows 18 May as the 18th in a US time zone', () => {
    // The bug: new Date('2026-05-18') is midnight UTC, the 17th in Chicago.
    const chicago = new Date(2026, 4, 18).toLocaleDateString('en-US', { timeZone: 'America/Chicago' })
    expect(formatDateOnly('2026-05-18', { timeZone: 'America/Chicago' })).toBe(chicago)
    expect(chicago).toBe('5/18/2026')
  })
})

/** Meeting, bill and version dates are calendar days: none may go through `new Date(<date field>).toLocaleDateString()`. */
describe('no date-only value is read as midnight UTC', () => {
  const files: string[] = []
  const walk = (dir: string) => {
    for (const f of readdirSync(dir)) {
      const p = join(dir, f)
      if (statSync(p).isDirectory()) walk(p)
      else if (/\.tsx?$/.test(f) && !/\.test\.tsx?$/.test(f)) files.push(p)
    }
  }
  walk(join(__dirname, '..'))
  const BAD = /new Date\([\w.?]*(?:meeting_date|_action_date|version_date|action\.date)\)\.toLocale/

  it('uses formatDateOnly for every such field', () => {
    const hits = files.flatMap((p) =>
      readFileSync(p, 'utf8')
        .split('\n')
        .map((line, i) => (BAD.test(line) ? `${p}:${i + 1}` : null))
        .filter(Boolean),
    )
    expect(hits).toEqual([])
  })
})

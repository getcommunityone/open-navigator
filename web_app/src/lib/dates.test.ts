import { readFileSync, readdirSync, statSync } from 'node:fs'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import { formatDateOnly, parseDateOnly } from './dates'

describe('formatDateOnly (#4422)', () => {
  const opts = { year: 'numeric', month: 'numeric', day: 'numeric' } as const
  const inZone = (tz: string, run: () => void) => {
    // Node rereads TZ when it changes, so a test can stand in a US time zone whatever the machine's zone is.
    const before = process.env.TZ
    process.env.TZ = tz
    try {
      run()
    } finally {
      if (before === undefined) delete process.env.TZ
      else process.env.TZ = before
    }
  }

  it('keeps the calendar day of a date-only value', () => {
    const d = parseDateOnly('2026-05-18')!
    expect([d.getFullYear(), d.getMonth(), d.getDate()]).toEqual([2026, 4, 18])
    expect(formatDateOnly('2026-05-18', opts)).toBe(new Date(2026, 4, 18).toLocaleDateString(undefined, opts))
  })

  it('reads the date part of an ISO date-time', () => {
    expect(parseDateOnly('2026-05-18T00:00:00Z')!.getDate()).toBe(18)
  })

  it('gives null for a missing or non-date value', () => {
    expect(formatDateOnly(null)).toBeNull()
    expect(formatDateOnly('')).toBeNull()
    expect(formatDateOnly('soon')).toBeNull()
  })

  it('shows 18 May as the 18th in a US time zone', () => {
    inZone('America/Chicago', () => {
      // The bug: new Date('2026-05-18') is midnight UTC, still the 17th in Chicago.
      expect(new Date('2026-05-18').getDate()).toBe(17)
      expect(parseDateOnly('2026-05-18')!.getDate()).toBe(18)
      expect(formatDateOnly('2026-05-18', { ...opts, timeZone: undefined })).toBe(new Date(2026, 4, 18).toLocaleDateString(undefined, opts))
      expect(new Date(2026, 4, 18).toLocaleDateString('en-US', opts)).toBe('5/18/2026')
    })
  })

  it('reads another date form as written', () => {
    inZone('America/Chicago', () => expect(formatDateOnly('May 18, 2026')).toBe(new Date(2026, 4, 18).toLocaleDateString()))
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

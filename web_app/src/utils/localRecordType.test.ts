import { describe, expect, it } from 'vitest'
import { formatDay } from '../lib/governingBodies'
import { localRecordType } from './localRecordType'

describe('localRecordType (#4427)', () => {
  it('capitalises a lower-case type', () => expect(localRecordType('resolution')).toBe('Resolution'))
  it('keeps a type as given', () => expect(localRecordType('Ordinance Amendment')).toBe('Ordinance Amendment'))
  it('says Local decision when there is no type', () => {
    expect(localRecordType(null)).toBe('Local decision')
    expect(localRecordType('  ')).toBe('Local decision')
  })
})

describe('formatDay on record pages (#4427)', () => {
  it('keeps a meeting day on its own day', () => expect(formatDay('2026-05-18')).toBe('May 18, 2026'))
  it('reads the day of a timestamp', () => expect(formatDay('2026-11-24T18:33:40')).toBe('Nov 24, 2026'))
})
